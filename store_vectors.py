import pickle
from qdrant_client import QdrantClient, models

# Load embeddings
with open("embeddings.pkl", "rb") as f:
    data = pickle.load(f)

chunks = data["chunks"]
embeddings = data["embeddings"]

# Create local persistent Qdrant database
client = QdrantClient(path="./qdrant_db")

collection_name = "insurance_policies"

# Create collection
if client.collection_exists(collection_name):
    client.delete_collection(collection_name)

client.create_collection(
    collection_name=collection_name,
    vectors_config=models.VectorParams(
        size=384,
        distance=models.Distance.COSINE
    )
)

# Prepare points
points = []

for i, chunk in enumerate(chunks):
    points.append(
        models.PointStruct(
            id=i,
            vector=embeddings[i].tolist(),
            payload={
                "text": chunk["text"],
                "source": chunk["source"],
                "page": chunk["page"]
            }
        )
    )

# Store vectors
client.upsert(
    collection_name=collection_name,
    points=points
)

# Verify storage
info = client.get_collection(collection_name)

print("\nQdrant storage successful!")
print("Collection:", collection_name)
print("Stored vectors:", info.points_count)

client.close()
