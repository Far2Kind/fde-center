"""M4.5 Hybrid retrieval: vector search + keyword score + cross-encoder rerank, evaluated on a golden set.
pip install openai pinecone sentence-transformers
The query must be embedded with the SAME model used at ingestion (M4.3/M4.4: text-embedding-3-small)."""
import json, os, re, time
from openai import OpenAI
from pinecone import Pinecone
from sentence_transformers import CrossEncoder

oai = OpenAI()
index = Pinecone(api_key=os.environ["PINECONE_API_KEY"]).Index(os.getenv("PINECONE_INDEX_NAME", "store-manuals"))
reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")  # small English reranker; use a multilingual one for Japanese text


def embed(q):
    return oai.embeddings.create(model="text-embedding-3-small", input=[q]).data[0].embedding


def keyword_score(query, text):
    q = set(re.findall(r"\w+", query.lower()))
    t = set(re.findall(r"\w+", text.lower()))
    return len(q & t) / max(1, len(q))  # share of query words found in the chunk, 0 to 1


def search(query, n=50, k=5, alpha=0.7, flt=None):
    t0 = time.time()
    res = index.query(vector=embed(query), top_k=n, include_metadata=True, filter=flt)
    t_vec = time.time() - t0
    cands = [(m.id, m.metadata.get("text", ""), alpha * m.score + (1 - alpha) * keyword_score(query, m.metadata.get("text", ""))) for m in res.matches]
    cands.sort(key=lambda c: c[2], reverse=True)
    t1 = time.time()
    scores = reranker.predict([(query, c[1]) for c in cands]) if cands else []
    t_rr = time.time() - t1
    ranked = sorted(zip([c[0] for c in cands], scores), key=lambda x: x[1], reverse=True)[:k]
    return [r[0] for r in ranked], t_vec, t_rr


def evaluate(path="tests/golden_queries.json", **kw):
    golden = json.load(open(path))  # [{"query": "...", "relevant_ids": ["manual1.txt#3"]}, ...]
    hit = rr = tv = tr = 0.0
    for g in golden:
        ids, a, b = search(g["query"], **kw)
        tv, tr = tv + a, tr + b
        ranks = [i for i, x in enumerate(ids, 1) if x in g["relevant_ids"]]
        hit += 1 if ranks else 0
        rr += 1 / ranks[0] if ranks else 0
    n = len(golden)
    print(f"{kw}  hit_rate@5={hit / n:.2f}  MRR={rr / n:.2f}  vector={tv / n * 1000:.0f}ms  rerank={tr / n * 1000:.0f}ms")


if __name__ == "__main__":
    evaluate(alpha=0.7, n=50)
    evaluate(alpha=0.5, n=50)
    evaluate(alpha=0.7, n=20)
