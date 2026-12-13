"""M7.5 Access control in RAG: filter Pinecone results by the stores in the caller's JWT (FastAPI, pinecone, PyJWT)."""
import os

import jwt  # pip install pyjwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from openai import OpenAI
from pinecone import Pinecone
from pydantic import BaseModel, Field

index = Pinecone(api_key=os.environ["PINECONE_API_KEY"]).Index(os.getenv("PINECONE_INDEX", "store-manuals"))
oai = OpenAI()
JWT_SECRET = os.environ.get("JWT_SECRET", "local-test-secret-change-me-at-least-32-bytes")  # local testing only; production verifies the IdP's RS256 key via JWKS
app = FastAPI()
bearer = HTTPBearer()


class QueryRequest(BaseModel):
    question: str = Field(min_length=3)


def caller_claims(creds: HTTPAuthorizationCredentials = Depends(bearer)) -> dict:
    try:
        claims = jwt.decode(creds.credentials, JWT_SECRET, algorithms=["HS256"])  # checks signature and exp
    except jwt.PyJWTError as e:
        raise HTTPException(status_code=401, detail=f"invalid token: {e}")
    stores = claims.get("allowed_stores")
    if not isinstance(stores, list) or not stores:
        raise HTTPException(status_code=403, detail="no allowed_stores claim")  # deny by default
    return claims


@app.post("/query")
def query_manual(body: QueryRequest, claims: dict = Depends(caller_claims)):
    stores = claims["allowed_stores"]
    vec = oai.embeddings.create(model="text-embedding-3-small", input=[body.question]).data[0].embedding
    res = index.query(vector=vec, top_k=5, include_metadata=True, filter={"store_id": {"$in": stores}})
    hits = [{"id": m.id, "score": round(m.score, 3), "store_id": m.metadata.get("store_id"),
             "source_doc_id": m.metadata.get("source_doc_id"), "text": m.metadata.get("text", "")[:300]} for m in res.matches]
    print(f"AUDIT user={claims.get('sub')} allowed_stores={stores} returned={[h['source_doc_id'] for h in hits]}")
    return {"user_id": claims.get("sub"), "hits": hits}


# Run: uvicorn access_rag:app --port 8000
# Test token: python -c "import jwt,time; print(jwt.encode({'sub':'u1','allowed_stores':['store-123'],'exp':int(time.time())+3600}, 'local-test-secret-change-me-at-least-32-bytes', algorithm='HS256'))"
