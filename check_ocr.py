from pathlib import Path
from pypdf import PdfReader

for pdf in Path("data/ocr").glob("*.pdf"):
    pages = PdfReader(pdf).pages
    texts = [page.extract_text() or "" for page in pages]
    empty = sum(1 for t in texts if len(t.strip()) < 50)
    total = sum(len(t) for t in texts)
    print(f"{pdf.name}: pages={len(pages)}, characters={total}, empty_pages={empty}")
