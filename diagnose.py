import pickle
from sentence_transformers import SentenceTransformer

with open("chunks.pkl", "rb") as f:
    chunks = pickle.load(f)

model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2",
    device="cpu"
)

tokenizer = model.tokenizer
bad = []

for i, chunk in enumerate(chunks):
    try:
        tokenizer(chunk["text"])
    except Exception as e:
        bad.append((i, repr(chunk["text"][:200]), str(e)))

print("Total chunks:", len(chunks))
print("Tokenizer failures:", len(bad))

for item in bad:
    print(item)
