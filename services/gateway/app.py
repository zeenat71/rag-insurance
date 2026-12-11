import json, time, uuid
from datetime import datetime, timezone
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Insurance RAG Gateway")

class Query(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)

def log(event, **data):
    print(json.dumps({"time": datetime.now(timezone.utc).isoformat(), "service": "gateway", "event": event, **data}), flush=True)

def call(url, body, timeout, request_id):
    try:
        r = httpx.post(url, json=body, timeout=timeout)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        log("upstream_error", request_id=request_id, url=url, error=type(e).__name__)
        raise HTTPException(503, "Service temporarily unavailable.")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/query")
def query(q: Query):
    request_id, start = str(uuid.uuid4()), time.time()
    found = call("http://retrieval:8000/retrieve", {"question": q.question, "top_k": q.top_k, "request_id": request_id}, 60, request_id)
    out = call("http://generation:8000/generate", {"question": q.question, "hits": found["hits"], "request_id": request_id}, 120, request_id)
    timings = {**found["timings"], "llm": out.pop("seconds"), "total": round(time.time() - start, 3)}
    for stage, value in timings.items():
        STAGE.labels(stage).observe(value)
    log("query_done", request_id=request_id, timings=timings, abstained=out["abstained"])
    return {"request_id": request_id, **out, "timings": timings, "contexts": [h["text"] for h in found["hits"]]}

from prometheus_fastapi_instrumentator import Instrumentator
Instrumentator().instrument(app).expose(app)

from prometheus_client import Histogram
STAGE = Histogram("rag_stage_seconds", "Time per RAG stage", ["stage"], buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 3, 5, 8, 13, 20, 30, 60))

