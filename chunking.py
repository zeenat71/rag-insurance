from pathlib import Path
from pypdf import PdfReader
import pickle

def create_chunks(pdf_folder, chunk_size=500, overlap=100):
    chunks = []

    for pdf in Path(pdf_folder).glob("*.pdf"):
        reader = PdfReader(pdf)

        for page_number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            text = " ".join(text.split())

            start = 0

            while start < len(text):
                end = start + chunk_size
                chunk_text = text[start:end]

                if chunk_text.strip():
                    chunks.append({
                        "text": chunk_text,
                        "source": pdf.name,
                        "page": page_number
                    })

                start += chunk_size - overlap

    return chunks


if __name__ == "__main__":
    chunks = create_chunks("data/ocr")

    with open("chunks.pkl", "wb") as f:
        pickle.dump(chunks, f)

    print("Total chunks:", len(chunks))
    print("Chunks saved successfully in chunks.pkl")
    print("\nFirst chunk:")
    print(chunks[0] if chunks else "No chunks found")