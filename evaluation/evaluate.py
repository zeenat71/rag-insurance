import csv, json, os, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
llm = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
JUDGE = os.getenv("JUDGE_MODEL", "gemini-3.5-flash-lite")
LABEL = os.getenv("LABEL", "k5_chunk256")
TOP_K = int(os.getenv("TOP_K", "5"))
LIMIT = int(os.getenv("LIMIT", "50"))
OUT = Path(f"evaluation/results_{LABEL}.jsonl")
METRICS = ["faithfulness", "answer_relevancy", "context_precision", "context_recall", "answer_correctness", "latency"]

try:
    text = Path("evaluation/eval_questions_50.csv").read_text(encoding="utf-8-sig")
except UnicodeDecodeError:
    text = Path("evaluation/eval_questions_50.csv").read_text(encoding="cp1252")
rows = list(csv.DictReader(text.splitlines()))


def judge(row, answer, contexts):
    chunks = "\n\n".join(f"CHUNK {i}: {c}" for i, c in enumerate(contexts, 1))
    prompt = f"""You are a strict evaluator of a RAG system. Return JSON only with these keys:
faithfulness: number 0-1, fraction of claims in ANSWER supported by the chunks
answer_relevancy: number 0-1, how directly ANSWER addresses QUESTION
answer_correctness: number 0-1, agreement of ANSWER with REFERENCE
context_recall: number 0-1, fraction of facts in REFERENCE found in the chunks
chunk_relevance: list of 0 or 1, one per chunk in order, 1 if useful for REFERENCE

QUESTION: {row['question']}
REFERENCE: {row['reference_answer']}
ANSWER: {answer}

{chunks}"""
    for attempt in range(1, 5):
        try:
            res = llm.models.generate_content(model=JUDGE, contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0))
            return json.loads(res.text)
        except Exception:
            if attempt == 4:
                raise
            time.sleep(15 * attempt)


def run(row):
    try:
        r = httpx.post("http://localhost:8000/query", json={"question": row["question"], "top_k": TOP_K}, timeout=180)
        r.raise_for_status()
        d = r.json()
        out = {"id": row["id"], "category": row["category"], "question": row["question"], "answer": d["answer"],
               "abstained": d["abstained"], "latency": d["timings"]["total"], "tokens": d["tokens"]}
        if row["category"] not in ("unanswerable", "irrelevant"):
            s = judge(row, d["answer"], d["contexts"])
            rel = s.pop("chunk_relevance")[:len(d["contexts"])]
            hits = [sum(rel[:i + 1]) / (i + 1) for i, v in enumerate(rel) if v]
            s["context_precision"] = sum(hits) / len(hits) if hits else 0
            if d["abstained"]:
                s.update(faithfulness=None, answer_relevancy=0, answer_correctness=0)
            out.update(s)
        return out
    except Exception as e:
        return {"id": row["id"], "error": f"{type(e).__name__}: {str(e)[:150]}"}


done = {}
if OUT.exists():
    for line in OUT.read_text(encoding="utf-8").splitlines():
        item = json.loads(line)
        if "error" not in item:
            done[item["id"]] = item

print("Verified answers:", sum(r.get("verified", "").strip().lower() == "yes" for r in rows), "of", len(rows))
todo = [r for r in rows[:LIMIT] if r["id"] not in done]
with ThreadPoolExecutor(int(os.getenv("WORKERS", "1"))) as pool, OUT.open("a", encoding="utf-8") as f:
    for item in pool.map(run, todo):
        f.write(json.dumps(item) + "\n")
        f.flush()
        print(item["id"], item.get("error", "ok"), flush=True)
        if "error" not in item:
            done[item["id"]] = item
        time.sleep(5)

items = list(done.values())
summary = {"config": LABEL, "questions": len(items)}
for m in METRICS:
    values = [i[m] for i in items if i.get(m) is not None]
    summary[m] = round(sum(values) / len(values), 3) if values else None
no_answer = [i for i in items if i["category"] in ("unanswerable", "irrelevant")]
answerable = [i for i in items if i not in no_answer]
summary["correct_abstention"] = f"{sum(i['abstained'] for i in no_answer)}/{len(no_answer)}"
summary["false_abstention"] = f"{sum(i['abstained'] for i in answerable)}/{len(answerable)}"
with open(f"evaluation/summary_{LABEL}.csv", "w", newline="") as f:
    w = csv.DictWriter(f, summary)
    w.writeheader()
    w.writerow(summary)
print(json.dumps(summary, indent=1))
