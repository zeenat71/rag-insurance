# Architecture

```mermaid
flowchart LR
  subgraph Online["Online pipeline (query)"]
    U[User] --> NG[Nginx load balancer]
    NG --> GW[Gateway replicas]
    GW --> RT[Retrieval replicas]
    RT --> EM[Embedding replicas]
    RT --> QD[(Qdrant cluster: 3 nodes, 3 shards, replication 2)]
    GW --> GN[Generation replicas]
    GN --> LLM[Gemini API]
  end
  subgraph Offline["Offline pipeline (ingestion)"]
    PDF[Policy PDFs] --> OCR[OCR for scanned files]
    OCR --> ING[Ingestion workers: parse, chunk, embed, dedupe]
    ING --> QD
  end
  subgraph Obs["Monitoring and logging"]
    PR[Prometheus] -. scrapes metrics .-> GW
    PR -.-> RT
    PR -.-> EM
    PR -.-> GN
    PR -.-> QD
    AL[Alloy] -. container logs .-> LK[Loki]
    GF[Grafana] --> PR
    GF --> LK
  end
```

## Request flow
1. Client sends `POST /query` to Nginx, which balances across gateway replicas.
2. Gateway calls Retrieval, which asks Embedding for the query vector and searches Qdrant (falls back to the next Qdrant node on failure).
3. Gateway sends the retrieved chunks to Generation, which calls Gemini with bounded retries.
4. The answer, source citations, timings and token counts are returned. Every stage logs structured JSON with a shared request ID.

## Design decisions
- Both pipelines use the same embedding model (`jina-embeddings-v2-small-en`) and the same chunking code (`common.py`).
- Each chunk is embedded with its policy title as prefix. This fixed retrieval mixing up policies.
- The point ID is derived from the document hash and chunk index, so re-ingestion never duplicates data.
- Changed documents are re-indexed and stale chunks are removed after the new ones are written, so queries keep working.
