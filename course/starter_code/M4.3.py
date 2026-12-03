"""M4.3 Chunk a manual, embed it and upsert to Pinecone, then run a similarity query (openai>=1, pinecone>=5)."""
import os
import tiktoken
from openai import OpenAI
from pinecone import Pinecone, ServerlessSpec

EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")  # 1536 dimensions
DIM = int(os.getenv("EMBED_DIM", "1536"))
INDEX = os.getenv("PINECONE_INDEX", "store-manuals")
NAMESPACE = "store-manuals"

oai = OpenAI()
pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
if not pc.has_index(INDEX):
    # The free Starter plan supports serverless indexes in AWS us-east-1
    pc.create_index(name=INDEX, dimension=DIM, metric="cosine", spec=ServerlessSpec(cloud="aws", region="us-east-1"))
index = pc.Index(INDEX)
enc = tiktoken.get_encoding("cl100k_base")  # the tokenizer used by text-embedding-3 models


def chunk_text(text, max_tokens=400, overlap=100):
    toks, out, i = enc.encode(text), [], 0
    while i < len(toks):
        end = min(i + max_tokens, len(toks))
        out.append(enc.decode(toks[i:end]))
        if end == len(toks):
            break
        i = end - overlap
    return out


def embed(texts):
    return [d.embedding for d in oai.embeddings.create(model=EMBED_MODEL, input=texts).data]


def upsert(doc_name, chunks):
    vecs = [{"id": f"{doc_name}#{i}", "values": v, "metadata": {"doc_name": doc_name, "chunk": i, "text": c}}
            for i, (c, v) in enumerate(zip(chunks, embed(chunks)))]
    for i in range(0, len(vecs), 100):
        index.upsert(vectors=vecs[i:i + 100], namespace=NAMESPACE)
    return len(vecs)


def search(question, top_k=3):
    res = index.query(vector=embed([question])[0], top_k=top_k, namespace=NAMESPACE, include_metadata=True)
    return [(m.id, round(m.score, 3), m.metadata["text"][:120]) for m in res.matches]


if __name__ == "__main__":
    text = open("store_manual.txt", encoding="utf-8").read()
    chunks = chunk_text(text)
    print("Upserted", upsert("store_manual.txt", chunks), "chunks")
    # New vectors can take a few seconds to become searchable
    for row in search("How do we handle cash overages at store opening?"):
        print(row)
