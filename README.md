# Insurance Policy Question-Answering System (RAGOps)

A Retrieval-Augmented Generation system for UBL Insurers policy wordings (motor, home, personal accident, domestic travel, international travel), built as two independently deployable pipelines that share a Qdrant cluster. See [docs/architecture.md](docs/architecture.md) for the diagram.

## Stack
Qdrant (3 nodes) | fastembed with `jinaai/jina-embeddings-v2-small-en` | Gemini API | FastAPI | Nginx | Docker Compose | Prometheus, Grafana, Loki (via Alloy) | Locust | custom LLM-judge evaluation

## Prerequisites
- Docker Desktop (about 6 GB RAM free) and Python 3.12+
- A Gemini API key
- Policy PDFs from https://ublinsurers.com/media/policy-wordings (the instructor-approved snapshot) saved as `data/raw/{motor,home,personal-accident,travel-domestic,travel-international}.pdf`
- Scanned PDFs (home, motor, personal-accident) need OCR into `data/ocr/`:
  ```
  docker run --rm -v "${PWD}/data:/data" jbarlow83/ocrmypdf-alpine --skip-text /data/raw/home.pdf /data/ocr/home.pdf
  ```
  (repeat for motor and personal-accident, then copy the two travel PDFs to `data/ocr/`)

## Deploy
```
copy .env.example .env      # then edit GEMINI_API_KEY
docker compose up --build -d --wait
docker compose run --rm ingestion          # offline pipeline: index all PDFs
```
Open: API http://localhost:8000/docs (see note), Grafana http://localhost:3000 (user `admin`, password from `GRAFANA_PASSWORD`), Prometheus http://localhost:9090.

The first start downloads the embedding model into the image (several minutes).

## API
| Method and path | Description |
|---|---|
| `POST /query` | Body `{"question": "...", "top_k": 5}` |
| `GET /health` | Liveness of a service |
| `GET /metrics` | Prometheus metrics of a service |

Example response of `POST /query`:
```json
{"request_id": "...", "answer": "... [1]", "abstained": false,
 "sources": [{"ref": 1, "source": "motor.pdf", "page": 1, "score": 0.83}],
 "timings": {"embedding": 0.1, "retrieval": 0.4, "llm": 1.2, "total": 1.8},
 "tokens": {"input": 1411, "output": 50}}
```
When the policies do not contain the answer, `abstained` is `true` and `sources` is empty.

## Offline pipeline (ingestion)
`ingest.py` parses and cleans each PDF, builds token-based chunks with metadata (document ID, source, page, section), embeds them and upserts into Qdrant.
- Duplicate prevention: document hash and chunk index give a deterministic point ID.
- Incremental: only new or changed documents are processed; stale chunks of a changed file are deleted afterwards.
- Failures are logged as JSON and do not stop the run.
- Workers: run several containers on different files, e.g.
  `docker compose run -d --rm ingestion python ingest.py data/ocr/home.pdf`

## Scaling
```
docker compose up -d --scale embedding=2 --scale retrieval=2 --scale generation=2 --scale gateway=2
```
Nginx re-resolves service names every 5 seconds, so new replicas receive traffic. Qdrant runs as 3 nodes; collections use 3 shards and replication factor 2, with persistent volumes.

## Monitoring and alerts
Grafana dashboard "RAG System": throughput, error rate, P50/P95/P99, time per stage, tokens, cost, CPU, memory, Qdrant statistics, logs. Prometheus alerts: ServiceDown, HighErrorRate, HighLatency (`monitoring/alerts.yml`). Logs are structured JSON with request IDs and no credentials.

## Dataset and evaluation questions
`evaluation/eval_questions_50.csv`: 50 questions with reference answers, source and page (15 simple, 10 complex, 10 cross-document, 5 exclusions, 5 unanswerable, 5 irrelevant). The `verified` column records manual verification against the PDF.
```
python evaluation/evaluate.py      # env: TOP_K, LABEL, LIMIT
python evaluation/compare.py       # table of all runs
```
Metrics (LLM judge, Ragas-equivalent): faithfulness, answer relevancy, context precision, context recall, answer correctness, latency, and abstention accuracy.

## Results
Measured on the question set (references manually verified: see report). Fill the remaining rows by running the experiments.

| Config | Faith. | Relev. | Prec. | Recall | Correct. | Latency (s) | Correct abstention | False abstention |
|---|---|---|---|---|---|---|---|---|
| title prefix, k=5, 256 tokens | 0.986 | 0.586 | 0.685 | 0.614 | 0.544 | 2.32 | 10/10 | 16/40 |
| title prefix, k=10, 256 tokens | 0.994 | 0.843 | 0.664 | 0.798 | 0.786 | 1.84 | 9/10 | 6/40 |

Load test and reliability results: see `loadtest/summary.csv`, `loadtest/graphs/` and `evidence/`.

## Tests
```
pip install locust pandas matplotlib
.\loadtest\run_loadtest.ps1 -Mode sim -Replicas 1,2,4     # infrastructure test, simulated LLM
.\loadtest\run_loadtest.ps1 -Mode real -Replicas 1 -Users 1,10
python loadtest\make_graphs.py
.\tests\failure_tests.ps1
```
Simulated-LLM results are reported separately from real end-to-end results.

## Known limitations
- The system runs on one laptop, so replica scaling shares the same CPU and RAM.
- The LLM judge is not identical to the Ragas library.
- OCR text of scanned policies contains errors that affect retrieval.
- Gemini free-tier rate limits cap real end-to-end throughput.
