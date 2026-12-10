from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient

# Load embedding model
model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2",
    device="cpu"
)

# Connect to local Qdrant
client = QdrantClient(path="./qdrant_db")

collection_name = "insurance_policies"

# Ask a question
query = input("\nAsk an insurance question: ")

# Convert question into embedding
query_vector = model.encode(
    query,
    convert_to_numpy=True
).tolist()

# Search relevant chunks
results = client.query_points(
    collection_name=collection_name,
    query=query_vector,
    limit=3
).points

# Display results
print("\n========== RETRIEVED POLICY INFORMATION ==========\n")

for i, result in enumerate(results, 1):
    print(f"Result {i}")
    print("Similarity Score:", round(result.score, 4))
    print("Source:", result.payload["source"])
    print("Page:", result.payload["page"])
    print("Text:", result.payload["text"])
    print("-" * 60)

client.close()
