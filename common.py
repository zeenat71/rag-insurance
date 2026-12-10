import os, re, hashlib, logging
os.environ.setdefault("HF_HOME", "D:/hf_cache")

from pathlib import Path
from pypdf import PdfReader
from tokenizers import Tokenizer

logging.getLogger("pypdf").setLevel(logging.ERROR)
MODEL_NAME = "jinaai/jina-embeddings-v2-small-en"
tokenizer = Tokenizer.from_pretrained(MODEL_NAME)
tokenizer.no_truncation()
tokenizer.no_padding()


def clean_text(text):
    text = text.encode("utf-8", "ignore").decode("utf-8")
    text = re.sub(r"[\x00-\x1f\x7f]", " ", text)
    return " ".join(text.split())


def is_heading(line):
    if not 3 < len(line) < 80 or not any(c.isalpha() for c in line):
        return False
    return line.isupper() or bool(re.match(r"(?i)(section|part)\s+(\d+|[ivx]+|[a-h])\b", line))


def read_words(pdf):
    words, section = [], "General"
    for page_no, page in enumerate(PdfReader(pdf).pages, start=1):
        for line in (page.extract_text() or "").splitlines():
            line = clean_text(line)
            if is_heading(line):
                section = line
            for word in line.split():
                n = len(tokenizer.encode(word, add_special_tokens=False).ids)
                words.append((word, n, page_no, section))
    return words


def create_chunks(pdf, size=256, overlap=0.1):
    words = read_words(pdf)
    full_text = " ".join(w[0] for w in words)
    doc_id = hashlib.sha256(full_text.encode()).hexdigest()
    chunks, start = [], 0

    while start < len(words):
        end, total = start, 0
        while end < len(words) and total + words[end][1] <= size - 2:
            total += words[end][1]
            end += 1
        end = max(end, start + 1)
        part = words[start:end]
        chunks.append({
            "document_id": doc_id,
            "chunk_index": len(chunks),
            "source": Path(pdf).name,
            "page": part[0][2],
            "page_end": part[-1][2],
            "section": part[0][3],
            "text": " ".join(w[0] for w in part),
        })
        if end == len(words):
            break
        back, kept = end, 0
        while back - 1 > start and kept + words[back - 1][1] <= int(size * overlap):
            back -= 1
            kept += words[back][1]
        start = back
    return chunks


if __name__ == "__main__":
    for size in (256, 512, 1024):
        print(f"\nChunk size {size}")
        for pdf in sorted(Path("data/ocr").glob("*.pdf")):
            chunks = create_chunks(pdf, size)
            print(f"  {pdf.name}: {len(chunks)} chunks")
    print("\nSample:", chunks[min(3, len(chunks) - 1)])
