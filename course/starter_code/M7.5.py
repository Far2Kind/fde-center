"""M7.5 Access control in RAG: filter Pinecone results by the stores in the caller's JWT (pinecone>=5, PyJWT)."""
import os
import jwt  # pip install pyjwt
from flask import Flask, jsonify, request
from openai import OpenAI
from pinecone import Pinecone

index = Pinecone(api_key=os.environ["PINECONE_API_KEY"]).Index(os.getenv("PINECONE_INDEX", "store-manual"))
oai = OpenAI()
JWT_SECRET = os.environ.get("JWT_SECRET", "local-test-secret-change-me-at-least-32-bytes")  # local testing only; production verifies the IdP's RS256 key via JWKS
app = Flask(__name__)


@app.post("/query")
def query_manual():
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return jsonify(error="missing token"), 401
    try:
        claims = jwt.decode(auth[7:], JWT_SECRET, algorithms=["HS256"])  # checks signature and exp
    except jwt.PyJWTError as e:
        return jsonify(error="invalid token", detail=str(e)), 401
    stores = claims.get("allowed_stores")
    if not isinstance(stores, list) or not stores:
        return jsonify(error="no allowed_stores claim"), 403  # deny by default
    question = (request.get_json(silent=True) or {}).get("question", "")
    if not question:
        return jsonify(error="question required"), 400
    vec = oai.embeddings.create(model="text-embedding-3-small", input=[question]).data[0].embedding
    res = index.query(vector=vec, top_k=5, include_metadata=True, filter={"store_id": {"$in": stores}})
    hits = [{"id": m.id, "score": round(m.score, 3), "store_id": m.metadata.get("store_id"),
             "source_doc_id": m.metadata.get("source_doc_id"), "text": m.metadata.get("text", "")[:300]} for m in res.matches]
    print(f"AUDIT user={claims.get('sub')} allowed_stores={stores} returned={[h['source_doc_id'] for h in hits]}")
    return jsonify(user_id=claims.get("sub"), hits=hits)


if __name__ == "__main__":
    # Test tokens: python -c "import jwt,time; print(jwt.encode({'sub':'u1','allowed_stores':['store-123'],'exp':int(time.time())+3600}, 'local-test-secret-change-me-at-least-32-bytes', algorithm='HS256'))"
    app.run(port=8000, debug=True)
