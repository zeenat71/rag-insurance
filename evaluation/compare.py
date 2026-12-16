import csv, glob

rows = []
for f in sorted(glob.glob("evaluation/summary_*.csv")):
    rows += list(csv.DictReader(open(f)))
cols = ["config", "questions", "faithfulness", "answer_relevancy", "context_precision",
        "context_recall", "answer_correctness", "latency", "correct_abstention", "false_abstention"]
print("| " + " | ".join(cols) + " |")
print("|" + "---|" * len(cols))
for r in rows:
    print("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
