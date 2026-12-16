import glob, os, re
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

os.makedirs("loadtest/graphs", exist_ok=True)
rows = []
for f in glob.glob("loadtest/results/*_stats.csv"):
    m = re.search(r"(sim|real)_r(\d+)_u(\d+)_stats\.csv", f)
    if not m:
        continue
    d = pd.read_csv(f)
    a = d[d["Name"] == "Aggregated"].iloc[0]
    requests, failures = a["Request Count"], a["Failure Count"]
    row = {"mode": m[1], "replicas": int(m[2]), "users": int(m[3]), "requests": requests,
           "throughput_rps": round(a["Requests/s"], 3), "avg_ms": round(a["Average Response Time"], 1),
           "p95_ms": a["95%"], "error_pct": round(100 * failures / requests, 2) if requests else None}
    stats = f.replace("_stats.csv", ".docker_stats.csv")
    if os.path.exists(stats):
        cpu, mem = {}, {}
        for line in open(stats, encoding="utf-8", errors="ignore"):
            parts = line.strip().split(",")
            if len(parts) < 3:
                continue
            svc = re.sub(r"^rag-insurance-|-\d+$", "", parts[0])
            try:
                cpu[svc] = max(cpu.get(svc, 0), float(parts[1].strip('%')))
                used = parts[2].split("/")[0].strip()
                value = float(re.findall(r"[\d.]+", used)[0]) * (1024 if "GiB" in used else 1)
                mem[svc] = max(mem.get(svc, 0), value)
            except Exception:
                pass
        row["peak_cpu_pct_by_service"] = str({k: round(v) for k, v in cpu.items() if k in ("gateway", "retrieval", "embedding", "generation")})
        row["peak_mem_mib_by_service"] = str({k: round(v) for k, v in mem.items() if k in ("gateway", "retrieval", "embedding", "generation")})
    rows.append(row)

df = pd.DataFrame(rows).sort_values(["mode", "replicas", "users"])
df.to_csv("loadtest/summary.csv", index=False)
print(df.drop(columns=[c for c in df.columns if c.startswith("peak_")]).to_string(index=False))

for mode, g in df.groupby("mode"):
    for col, title in (("throughput_rps", "Throughput (req/s)"), ("avg_ms", "Average latency (ms)"),
                       ("p95_ms", "P95 latency (ms)"), ("error_pct", "Error rate (%)")):
        plt.figure(figsize=(6, 4))
        for r, h in g.groupby("replicas"):
            plt.plot(h["users"], h[col], marker="o", label=f"{r} replica(s)")
        plt.xlabel("Concurrent users"); plt.ylabel(title)
        plt.title(f"{title} ({'simulated LLM' if mode == 'sim' else 'real LLM'})")
        plt.legend(); plt.grid(alpha=.3); plt.tight_layout()
        plt.savefig(f"loadtest/graphs/{mode}_{col}.png", dpi=120); plt.close()
print("Graphs saved in loadtest/graphs")
