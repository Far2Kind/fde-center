"""M4.4 RAG end to end: chunk, embed, upsert, retrieve, answer with citations (openai>=1, pinecone>=5)."""
import os
import tiktoken
from openai import OpenAI
from pinecone import Pinecone, ServerlessSpec

EMBED_MODEL = "text-embedding-3-small"
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-6-luna")
INDEX = os.getenv("PINECONE_INDEX_NAME", "store-manuals")
CHUNK_TOKENS, OVERLAP = 500, 50
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.35"))  # tune on your own data; good thresholds differ by model and corpus

oai = OpenAI()
pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
if not pc.has_index(INDEX):
    pc.create_index(name=INDEX, dimension=1536, metric="cosine", spec=ServerlessSpec(cloud="aws", region="us-east-1"))
index = pc.Index(INDEX)
enc = tiktoken.get_encoding("cl100k_base")


def chunk_text(text):
    toks, out, i = enc.encode(text), [], 0
    while i < len(toks):
        out.append(enc.decode(toks[i:i + CHUNK_TOKENS]))
        if i + CHUNK_TOKENS >= len(toks):
            break
        i += CHUNK_TOKENS - OVERLAP
    return out


def embed(texts):
    return [d.embedding for d in oai.embeddings.create(model=EMBED_MODEL, input=texts).data]


def upsert_doc(doc_name, text):
    chunks = chunk_text(text)
    vecs = [{"id": f"{doc_name}#{i}", "values": v, "metadata": {"doc_name": doc_name, "chunk": i, "text": c}}
            for i, (c, v) in enumerate(zip(chunks, embed(chunks)))]
    index.upsert(vectors=vecs)
    print(f"Upserted {len(vecs)} chunks for {doc_name}")
    return len(vecs)


def retrieve(question, top_k=6):
    res = index.query(vector=embed([question])[0], top_k=top_k, include_metadata=True)
    return [{"id": m.id, "score": m.score, "text": m.metadata["text"]} for m in res.matches if m.score >= MIN_SCORE]


SYSTEM = ("You answer store operations questions using only the excerpts provided. "
          "After each sentence that uses an excerpt, add its id in square brackets, e.g. [manual1.txt#0]. "
          "If the excerpts do not contain the answer, say: I don't know based on the provided documents. "
          "End with a block that starts with 'Sources:' and lists each excerpt id you used, one per line.")


def answer(question, hits):
    context = "\n\n".join(f"[{h['id']}]\n{h['text']}" for h in hits) or "(no excerpts found)"
    resp = oai.chat.completions.create(model=LLM_MODEL, max_completion_tokens=1200, messages=[
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Excerpts:\n{context}\n\nQuestion: {question}"}])
    return resp.choices[0].message.content


if __name__ == "__main__":
    total = sum(upsert_doc(d, open(d, encoding="utf-8").read()) for d in ["manual1.txt", "manual2.txt", "manual3.txt"])
    print("Total chunks:", total)
    q = "Can we accept partial refunds for accessories within 7 days?"
    hits = retrieve(q)
    for h in hits:
        print(f"{h['id']}  score={h['score']:.3f}  {h['text'][:80]!r}")
    print("\n=== ANSWER ===\n" + answer(q, hits))
