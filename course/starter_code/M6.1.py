"""M6.1 FastAPI service for the store-manual assistant: lifespan setup, /health, /ready, /query, /metrics."""
import asyncio, logging, time, uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from prometheus_client import Counter, Histogram, make_asgi_app
from pydantic import BaseModel, Field

log = logging.getLogger("assistant")
logging.basicConfig(level=logging.INFO, format="%(message)s")
REQUESTS = Counter("rag_requests_total", "RAG requests", ["status"])
LATENCY = Histogram("rag_latency_seconds", "RAG latency in seconds")


async def query_rag(store_id: str, question: str, top_k: int) -> dict:
    """Replace with your M4.4 retrieve() + answer()."""
    await asyncio.sleep(0.1)
    return {"answers": [{"text": "Reset POS: hold the power button for 10 seconds.", "doc_id": "pos-manual#2", "score": 0.82}]}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create clients once here (Pinecone index, OpenAI client, DB pool) and store them on app.state
    app.state.ready = True
    log.info("startup: clients ready")
    yield
    log.info("shutdown: closing clients")


app = FastAPI(title="store-manual-assistant", lifespan=lifespan)
app.mount("/metrics", make_asgi_app())


class QueryRequest(BaseModel):
    store_id: str = Field(examples=["S123"])
    question: str = Field(min_length=3, examples=["How to reset the POS?"])
    top_k: int = Field(5, ge=1, le=20)


@app.get("/health")
async def health():  # liveness: the process is up
    return {"status": "ok"}


@app.get("/ready")
async def ready():  # readiness: dependencies usable, else 503 so the platform stops sending traffic
    if not getattr(app.state, "ready", False):
        raise HTTPException(status_code=503, detail="dependencies not ready")
    return {"ready": True}


@app.post("/query")
async def query(req: QueryRequest, request: Request):
    rid = request.headers.get("x-request-id") or str(uuid.uuid4())
    t0 = time.time()
    try:
        result = await asyncio.wait_for(query_rag(req.store_id, req.question, req.top_k), timeout=12)
    except asyncio.TimeoutError:
        REQUESTS.labels("timeout").inc()
        raise HTTPException(status_code=504, detail="rag timeout")
    except Exception:
        REQUESTS.labels("error").inc()
        log.exception("rag failure request_id=%s", rid)
        raise HTTPException(status_code=500, detail="internal error")
    ms = int((time.time() - t0) * 1000)
    LATENCY.observe(ms / 1000)
    REQUESTS.labels("ok").inc()
    log.info({"event": "query", "request_id": rid, "store_id": req.store_id, "latency_ms": ms})
    return {"request_id": rid, "store_id": req.store_id, "answers": result["answers"], "latency_ms": ms}
