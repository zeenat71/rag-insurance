import os, json, time, uuid
from datetime import datetime, timezone
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from google import genai
from google.genai import types
from common import MODEL_NAME

load_dotenv()
COLLECTION = os.getenv("COLLECTION", "insurance_256_10")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
TOP_K = int(os.getenv("TOP_K", "5"))
ABSTAIN = "The policy documents do not provide enough information to answer this question."

app = FastAPI(title="Insurance RAG API")
embedder = TextEmbedding(MODEL_NAME, cache_dir=os.getenv("FASTEMBED_CACHE", "D:/hf_cache/fastembed"))
qdrant = QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"), timeout=10)
llm = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                   http_options=types.HttpOptions(timeout=30000))


class Query(BaseModel):
    question: str = Field(min_length=3, max_length=500)


def log(event, **data):
    print(json.dumps({"time": datetime.now(timezone.utc).isoformat(),
                      "service": "api", "event": event, **data}), flush=True)


def generate(prompt, request_id):
    for attempt in range(1, 4):
        try:
            return llm.models.generate_content(model=LLM_MODEL, contents=prompt)
        except Exception as e:
            log("llm_error", request_id=request_id, attempt=attempt, error=type(e).__name__)
            if attempt < 3:
                time.sleep(2 ** attempt)
    raise HTTPException(503, "LLM service unavailable. Please try again later.")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/query")
def query(q: Query):
    request_id = str(uuid.uuid4())
    start = time.time()
    vector = next(iter(embedder.query_embed(q.question))).tolist()
    embedded = time.time()
    try:
        hits = qdrant.query_points(COLLECTION, query=vector, limit=TOP_K).points
    except Exception as e:
        log("qdrant_error", request_id=request_id, error=type(e).__name__)
        raise HTTPException(503, "Search service unavailable.")
    retrieved = time.time()

    context = "\n\n".join(
        f"[{i}] Source: {h.payload['source']}, page {h.payload['page']}\n{h.payload['text']}"
        for i, h in enumerate(hits, 1))
    prompt = (
        "You are an insurance policy assistant. Answer using ONLY the context. "
        "Cite sources as [1], [2]. If the context does not contain the answer, "
        f"reply exactly: {ABSTAIN}\n\nCONTEXT:\n{context}\n\nQUESTION: {q.question}")
    response = generate(prompt, request_id)
    answer = (response.text or ABSTAIN).strip()
    abstained = ABSTAIN in answer
    usage = response.usage_metadata

    result = {
        "request_id": request_id,
        "answer": answer,
        "abstained": abstained,
        "sources": [] if abstained else [
            {"ref": i, "source": h.payload["source"], "page": h.payload["page"],
             "score": round(h.score, 4)} for i, h in enumerate(hits, 1)],
        "timings": {"embedding": round(embedded - start, 3),
                    "retrieval": round(retrieved - embedded, 3),
                    "llm": round(time.time() - retrieved, 3),
                    "total": round(time.time() - start, 3)},
        "tokens": {"input": usage.prompt_token_count, "output": usage.candidates_token_count},
    }
    log("query_done", request_id=request_id, abstained=abstained, timings=result["timings"],
        document_ids=sorted({h.payload["document_id"][:12] for h in hits}))
    return result