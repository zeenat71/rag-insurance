from fastapi import FastAPI
from pydantic import BaseModel, Field
from fastembed import TextEmbedding

app = FastAPI(title="Embedding Service")
model = TextEmbedding("jinaai/jina-embeddings-v2-small-en", cache_dir="/models")


class Request(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=64)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/embed")
def embed(r: Request):
    return {"vectors": [v.tolist() for v in model.embed(r.texts, batch_size=4)]}

from prometheus_fastapi_instrumentator import Instrumentator
Instrumentator().instrument(app).expose(app)
