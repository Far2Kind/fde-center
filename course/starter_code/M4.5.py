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


def tokens(text):
    # \w+ finds words in English; Japanese has no spaces, so use character bigrams for CJK text
    words = re.findall(r"[a-z0-9]+", text.lower())
    cjk = re.sub(r"[^\u3040-\u30ff\u4e00-\u9fff]", "", text)
    return set(words) | {cjk[i:i + 2] for i in range(len(cjk) - 1)}


def keyword_score(query, text):
    q, t = tokens(query), tokens(text)
    return len(q & t) / max(1, len(q))  # share of query terms found in the chunk, 0 to 1


def search(query, n=50, k=5, alpha=0.7, flt=None, retrieve=100):
    # 1) vector search for a wide pool, 2) hybrid score, 3) keep the top n, 4) rerank only those n
    # Note: the keyword score only re-scores the vector pool. A real hybrid also runs a separate
    # keyword (BM25 or sparse) search and merges both lists, so exact SKUs missed by vectors still appear.
    t0 = time.time()
    res = index.query(vector=embed(query), top_k=retrieve, include_metadata=True, filter=flt)
    t_vec = time.time() - t0
    cands = [(m.id, m.metadata.get("text", ""), alpha * m.score + (1 - alpha) * keyword_score(query, m.metadata.get("text", ""))) for m in res.matches]
    cands = sorted(cands, key=lambda c: c[2], reverse=True)[:n]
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
