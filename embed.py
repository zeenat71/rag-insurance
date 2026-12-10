import pickle
from sentence_transformers import SentenceTransformer

with open("chunks.pkl", "rb") as f:
    chunks = pickle.load(f)

print("Original chunks:", len(chunks))

model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2",
    device="cpu"
)

valid_chunks = []
texts = []
skipped = []

for i, chunk in enumerate(chunks):
    try:
        model.tokenizer(chunk["text"])
        valid_chunks.append(chunk)
        texts.append(chunk["text"])
    except Exception:
        skipped.append(i)

print("Valid chunks:", len(valid_chunks))
print("Skipped chunks:", skipped)

embeddings = model.encode(
    texts,
    show_progress_bar=True,
    convert_to_numpy=True
)

data = {
    "chunks": valid_chunks,
    "embeddings": embeddings
}

with open("embeddings.pkl", "wb") as f:
    pickle.dump(data, f)

print("\nEmbedding generation complete!")
print("Embedding shape:", embeddings.shape)
print("Saved embeddings.pkl")
