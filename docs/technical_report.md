# Technical Report: Insurance Policy RAG System

> Draft. Items marked **TODO** need your measured results. Replace them before submitting.

## 1. Objective and scope
Production-oriented RAG system answering questions on five UBL Insurers policy wordings, with independent scaling, monitoring, centralized logging, evaluation and load testing.

## 2. Architecture
See `docs/architecture.md`. Offline ingestion and online query pipelines share a 3-node Qdrant cluster and the same embedding model and chunking code. Services communicate via REST. Nginx balances gateway replicas.

## 3. Dataset and preprocessing
Five PDFs (downloaded 10 December 2026). Home, motor and personal accident PDFs were scanned images, so OCR (OCRmyPDF) was applied; the two travel PDFs contain text. Chunking is token-based (256 tokens, 10% overlap in the main configuration) and stores document ID, page, section and source.

## 4. Engineering decisions
- Qdrant with 3 shards, replication factor 2, persistent volumes.
- Deterministic point IDs prevent duplicates; re-indexing is non-blocking.
- Timeouts, bounded retries (embedding 3, LLM 3 with backoff) and fallbacks across Qdrant nodes; graceful 503 messages.
- API key from environment (`.env`, not committed).

## 5. Experiments
| Experiment | Finding |
|---|---|
| No policy title in chunks | Questions about the private car policy retrieved travel chunks and the system wrongly abstained. |
| Policy title prefix | The motor medical-expense question changed from wrong abstention to the correct Rs. 700 answer. |
| Top-k 5 vs 10 | See table. Recall and correctness rose strongly; precision fell slightly; one correct abstention was lost. |
| **TODO** top-k 3, chunk size 512, overlap 20% | Run `evaluation/compare.py` and add the table. |

(Insert the comparison table from `evaluation/compare.py`.)

Trade-offs to discuss: quality vs latency vs tokens (cost) vs memory. **TODO**: average input tokens per configuration.

## 6. Monitoring and logging
Prometheus metrics, Grafana dashboard and Loki logs. Alerts: ServiceDown and HighErrorRate were triggered during testing (evidence in `evidence/alerts_test.txt`). **TODO**: demonstrate HighLatency during the load test.

## 7. Load testing
**TODO**: results table and graphs from `loadtest/summary.csv`. Report separately: simulated LLM (infrastructure) and real LLM. Document Gemini rate limits for the chosen model and the observed bottlenecks (likely CPU of the embedding service on a 4-core laptop, and the LLM API).

## 8. Reliability tests
| Scenario | Evidence | Result |
|---|---|---|
| Embedding replica fails | `evidence/failure_embedding.txt` | **TODO** |
| Qdrant node fails | `evidence/qdrant_failure.txt` | Search continued via another node; failure logged |
| LLM unavailable | `evidence/failure_llm.txt` | **TODO** |
| Invalid document | `evidence/failure_invalid_doc.txt` | **TODO** |
| Duplicate document | `evidence/duplicate_test.txt` | No duplicates (139 vectors before and after) |
| High load | load test | **TODO** |
| No relevant context | `evidence/abstain_test.txt` | Abstained |

## 9. Limitations
Single machine; LLM-judge evaluation instead of Ragas; OCR noise; reference answers written from the policy text and manually verified (**TODO**: state how many are verified).

## 10. Improvements
Hybrid dense and sparse search, reranking, Redis caching, asynchronous ingestion with a message queue, Kubernetes autoscaling, CI with automated RAG evaluation.
