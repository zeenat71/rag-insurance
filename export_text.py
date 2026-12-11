from pathlib import Path
from pypdf import PdfReader

for name in ("travel-international",):
    for n, page in enumerate(PdfReader(f"data/ocr/{name}.pdf").pages, 1):
        with open("D:/policy_text_2.txt", "a", encoding="utf-8", errors="ignore") as f:
            f.write(f"\n=== {name}.pdf page {n} ===\n{page.extract_text() or ''}")


