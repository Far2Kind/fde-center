"""Store-manual MCP server (official MCP Python SDK, mcp>=2).

Tools:     faq_search(query, top_k)  -> top passages with doc_id and score
Resources: manual://{doc_id}         -> full text of one manual section

Runs with sample data when PINECONE_API_KEY is not set, so you can test right away.
Run (stdio, for Claude Code / Claude Desktop):   python mcp_server.py
Run (HTTP, for remote clients):                   MCP_TRANSPORT=streamable-http python mcp_server.py
Inspect interactively:                            mcp dev mcp_server.py
"""
import os
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

mcp = MCPServer("store-manuals")

SAMPLE = {
    "close-01": "Closing checklist: count the cash drawer, lock the stockroom, switch off demo devices, set the alarm.",
    "sim-02": "SIM activation: check ID, insert the SIM, restart the phone, confirm signal and a test call.",
    "return-03": "Returns: accept within 14 days with receipt. Devices must be undamaged. Log the return in POS.",
}
USE_PINECONE = bool(os.getenv("PINECONE_API_KEY"))

if USE_PINECONE:
    from openai import OpenAI
    from pinecone import Pinecone
    oai = OpenAI()  # reads OPENAI_API_KEY
    index = Pinecone(api_key=os.environ["PINECONE_API_KEY"]).Index(os.getenv("PINECONE_INDEX", "store-manuals"))
    EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")  # must match the model used at ingestion


def _search(query: str, top_k: int) -> list[dict]:
    if USE_PINECONE:
        vec = oai.embeddings.create(model=EMBED_MODEL, input=[query]).data[0].embedding
        res = index.query(vector=vec, top_k=top_k, include_metadata=True)
        return [{"doc_id": m.id, "score": round(m.score, 3), "snippet": (m.metadata or {}).get("text", "")[:500]} for m in res.matches]
    words = set(query.lower().split())
    scored = sorted(((len(words & set(t.lower().replace(":", " ").split())), k, t) for k, t in SAMPLE.items()), reverse=True)
    return [{"doc_id": k, "score": s, "snippet": t} for s, k, t in scored[:top_k] if s > 0]


@mcp.tool()
def faq_search(query: str, top_k: int = 3) -> list[dict]:
    """Search the store operations manuals. Returns the best passages with doc_id and score."""
    if not query.strip():
        raise ToolError("query must not be empty")  # sent to the model as a tool error (isError: true) with this message
    if not 1 <= top_k <= 10:
        raise ToolError("top_k must be between 1 and 10")
    return _search(query, top_k)


@mcp.resource("manual://{doc_id}")
def manual_section(doc_id: str) -> str:
    """Full text of one manual section."""
    if USE_PINECONE:
        rec = index.fetch(ids=[doc_id]).vectors.get(doc_id)
        return (rec.metadata or {}).get("text", "") if rec else f"No section {doc_id}"
    return SAMPLE.get(doc_id, f"No section {doc_id}")


if __name__ == "__main__":
    mcp.run(transport=os.getenv("MCP_TRANSPORT", "stdio"))
