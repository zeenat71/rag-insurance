import os, json, time
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from google import genai
from google.genai import types

app = FastAPI(title="Generation Service")
MODEL = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
SIMULATE = os.getenv("SIMULATE_LLM", "false") == "true"
ABSTAIN = "The policy documents do not provide enough information to answer this question."
llm = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(timeout=30000))

class Request(BaseModel):
    question: str
    hits: list[dict]
    request_id: str = ""

def log(event, **data):
    print(json.dumps({"time": datetime.now(timezone.utc).isoformat(), "service": "generation", "event": event, **data}), flush=True)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/generate")
def generate(r: Request):
    start = time.time()
    context = "\n\n".join(f"[{i}] Source: {h['source']}, page {h['page']}\n{h['text']}" for i, h in enumerate(r.hits, 1))
    prompt = ("You are an insurance policy assistant. Answer using ONLY the context. Cite sources as [1], [2]. "
              f"If the context does not contain the answer, reply exactly: {ABSTAIN}\n\nCONTEXT:\n{context}\n\nQUESTION: {r.question}")
    tokens = {"input": 0, "output": 0}
    if SIMULATE:
        time.sleep(1)
        answer = "Simulated answer [1]"
    else:
        for attempt in (1, 2, 3):
            try:
                res = llm.models.generate_content(model=MODEL, contents=prompt)
                break
            except Exception as e:
                log("llm_error", request_id=r.request_id, attempt=attempt, error=type(e).__name__)
                if attempt == 3:
                    raise HTTPException(503, "LLM service unavailable.")
                time.sleep(2 ** attempt)
        answer = (res.text or ABSTAIN).strip()
        tokens = {"input": res.usage_metadata.prompt_token_count, "output": res.usage_metadata.candidates_token_count}
    abstained = ABSTAIN in answer
    sources = [] if abstained else [{"ref": i, "source": h["source"], "page": h["page"], "score": h["score"]} for i, h in enumerate(r.hits, 1)]
    seconds = round(time.time() - start, 3)
    log("generated", request_id=r.request_id, seconds=seconds, abstained=abstained, tokens=tokens)
    return {"answer": answer, "abstained": abstained, "sources": sources, "tokens": tokens, "seconds": seconds}
