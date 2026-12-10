import os, json, time
from datetime import datetime, timezone
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from qdrant_client import QdrantClient

app = FastAPI(title="Retrieval Service")
COLLECTION = os.getenv("COLLECTION", "insurance_256_10")
clients = [QdrantClient(url=f"http://qdrant{i}:6333", timeout=5, check_compatibility=False)
           for i in (1, 2, 3)]


class Request(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)
    request_id: str = ""


def log(event, **data):
    print(json.dumps({"time": datetime.now(timezone.utc).isoformat(),
                      "service": "retrieval", "event": event, **data}), flush=True)


def embed(text, request_id):
    for attempt in (1, 2, 3):
        try:
            r = httpx.post("http://embedding:8000/embed", json={"texts": [text]}, timeout=20)
            r.raise_for_status()
            return r.json()["vectors"][0]
        except Exception as e:
            log("embedding_error", request_id=request_id, attempt=attempt, error=type(e).__name__)
            time.sleep(attempt)
    raise HTTPException(503, "Embedding service unavailable.")


def search(vector, top_k, request_id):
    for node, client in enumerate(clients, 1):
        try:
            return client.query_points(COLLECTION, query=vector, limit=top_k).points
        except Exception as e:
            log("qdrant_error", request_id=request_id, node=node, error=type(e).__name__)
    raise HTTPException(503, "Search service unavailable.")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/retrieve")
def retrieve(r: Request):
    start = time.time()
    vector = embed(r.question, r.request_id)
    embedded = time.time()
    hits = search(vector, r.top_k, r.request_id)
    timings = {"embedding": round(embedded - start, 3),
               "retrieval": round(time.time() - embedded, 3)}
    log("retrieved", request_id=r.request_id, timings=timings,
        document_ids=sorted({h.payload["document_id"][:12] for h in hits}))
    return {"hits": [{**h.payload, "score": round(h.score, 4)} for h in hits], "timings": timings}

from prometheus_fastapi_instrumentator import Instrumentator
Instrumentator().instrument(app).expose(app)
