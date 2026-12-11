import json
P = {
 "Throughput (req/s)": ['sum(rate(http_requests_total{job="gateway",handler="/query"}[1m]))'],
 "Error rate": ['(sum(rate(http_requests_total{job="gateway",handler="/query",status="5xx"}[5m])) or vector(0)) / sum(rate(http_requests_total{job="gateway",handler="/query"}[5m]))'],
 "Latency P50 P95 P99 (s)": [f'histogram_quantile({q}, sum by (le) (rate(rag_stage_seconds_bucket{{stage="total"}}[5m])))' for q in (0.5, 0.95, 0.99)],
 "Average time per stage (s)": ['rate(rag_stage_seconds_sum[5m]) / rate(rag_stage_seconds_count[5m])'],
 "Tokens": ['sum by (type) (llm_tokens_total)'],
 "LLM cost (USD) and errors": ['sum(llm_cost_usd_total)', 'sum(llm_errors_total)'],
 "CPU (cores)": ['rate(process_cpu_seconds_total[1m])'],
 "Memory (bytes)": ['process_resident_memory_bytes'],
 "Qdrant collections": ['{job="qdrant",__name__=~"collection.*"}'],
 "Qdrant avg response (s)": ['rest_responses_avg_duration_seconds{job="qdrant"}'],
}
panels = [{"id": i + 1, "title": t, "type": "timeseries", "datasource": {"uid": "prom", "type": "prometheus"},
           "gridPos": {"x": 12 * (i % 2), "y": 8 * (i // 2), "w": 12, "h": 8},
           "targets": [{"expr": e, "refId": "ABC"[n]} for n, e in enumerate(q)]} for i, (t, q) in enumerate(P.items())]
panels.append({"id": 99, "title": "Logs", "type": "logs", "datasource": {"uid": "loki", "type": "loki"},
               "gridPos": {"x": 0, "y": 40, "w": 24, "h": 10},
               "targets": [{"refId": "A", "expr": '{service=~"gateway|retrieval|generation|embedding"} |= "event"'}]})
json.dump({"uid": "rag", "title": "RAG System", "panels": panels, "time": {"from": "now-30m", "to": "now"}, "refresh": "10s"},
          open("monitoring/grafana/dashboards/rag.json", "w"), indent=1)

