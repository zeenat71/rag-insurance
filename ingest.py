import os, sys, json, uuid, time
from pathlib import Path
from datetime import datetime, timezone
from common import create_chunks, MODEL_NAME
from fastembed import TextEmbedding
from qdrant_client import QdrantClient, models

SIZE = int(os.getenv("CHUNK_SIZE", "256"))
OVERLAP = float(os.getenv("OVERLAP", "0.1"))
TITLES = {"motor": "Motor (private car) insurance policy", "home": "Home insurance policy", "personal-accident": "Personal accident insurance policy", "travel-domestic": "Domestic travel insurance policy", "travel-international": "International travel insurance policy"}
COLLECTION = f"insurance_{SIZE}_{int(OVERLAP * 100)}_title"

client = QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"), timeout=60)
model = TextEmbedding(MODEL_NAME, cache_dir=os.getenv("FASTEMBED_CACHE", "D:/hf_cache/fastembed"))


def log(event, **data):
    print(json.dumps({"time": datetime.now(timezone.utc).isoformat(),
                      "service": "ingestion", "event": event, **data}), flush=True)


def match(key, value):
    return models.FieldCondition(key=key, match=models.MatchValue(value=value))


def setup():
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            COLLECTION,
            vectors_config=models.VectorParams(size=512, distance=models.Distance.COSINE),
            shard_number=3,
            replication_factor=2,
        )
        for field in ("document_id", "source"):
            client.create_payload_index(COLLECTION, field, models.PayloadSchemaType.KEYWORD)


def ingest(pdf):
    start = time.time()
    chunks = create_chunks(pdf, SIZE, OVERLAP)
    if not chunks:
        raise ValueError("No text found in PDF")
    doc_id = chunks[0]["document_id"]

    found = client.count(COLLECTION, count_filter=models.Filter(
        must=[match("document_id", doc_id)]), exact=True).count
    if found == len(chunks):
        log("duplicate_skipped", file=pdf.name, document_id=doc_id)
        return

    vectors = model.embed([TITLES.get(pdf.stem, pdf.stem) + ". " + c["text"] for c in chunks], batch_size=4)
    points = [models.PointStruct(
        id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{doc_id}:{c['chunk_index']}")),
        vector=v.tolist(), payload=c) for c, v in zip(chunks, vectors)]
    client.upsert(COLLECTION, points=points, wait=True)

    client.delete(COLLECTION, points_selector=models.FilterSelector(filter=models.Filter(
        must=[match("source", pdf.name)], must_not=[match("document_id", doc_id)])))
    log("indexed", file=pdf.name, document_id=doc_id, chunks=len(chunks),
        seconds=round(time.time() - start, 2))


if __name__ == "__main__":
    setup()
    files = [Path(a) for a in sys.argv[1:]] or sorted(Path("data/ocr").glob("*.pdf"))
    for pdf in files:
        try:
            ingest(pdf)
        except Exception as e:
            log("failed", file=pdf.name, error=str(e))
    log("done", collection=COLLECTION, vectors=client.count(COLLECTION, exact=True).count)
