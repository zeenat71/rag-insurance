import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient

# Load environment variables
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("Gemini API key not found!")

# Initialize Gemini
gemini = genai.Client(api_key=api_key)

# Load embedding model
print("Loading embedding model...")
model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2",
    device="cpu"
)

# Connect to Qdrant
client = QdrantClient(path=str(BASE_DIR / "qdrant_db"))
collection_name = "insurance_policies"


def ask_question(question):

    # Convert question into embedding
    query_vector = model.encode(
        question,
        convert_to_numpy=True
    ).tolist()

    # Retrieve top 3 relevant chunks
    results = client.query_points(
        collection_name=collection_name,
        query=query_vector,
        limit=3
    ).points

    if not results:
        return "No relevant insurance information found."

    # Prepare context for Gemini
    context = ""

    for i, result in enumerate(results, 1):
        payload = result.payload

        context += f"""
        [Information {i}]
        Source: {payload.get('source', 'Unknown')}
        Page: {payload.get('page', 'Unknown')}
        Text: {payload.get('text', '')}
        """

    # Create prompt
    prompt = f"""
    You are an insurance policy assistant.

    Answer the user's question using ONLY the
    insurance policy information provided below.

    Rules:
    1. Do not make up information.
    2. If the answer is not available in the context,
       clearly say that the policy documents do not
       provide enough information.
    3. Give a clear and simple answer.
    4. Mention the source PDF and page number
       supporting your answer.
    5. Do not assume anything that is not written
       in the policy.

    INSURANCE POLICY CONTEXT:
    {context}

    USER QUESTION:
    {question}
    """

    # Generate answer using Gemini
    response = gemini.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    print("\n========== INSURANCE ANSWER ==========\n")
    print(response.text)

    print("\n========== RETRIEVED SOURCES ==========\n")

    for i, result in enumerate(results, 1):
        payload = result.payload
        print(f"{i}. {payload.get('source', 'Unknown')}")
        print(f"   Page: {payload.get('page', 'Unknown')}")
        print(f"   Similarity: {result.score:.4f}")

    print("\n" + "=" * 50)


if __name__ == "__main__":

    print("\nINSURANCE RAG CHATBOT")
    print("Type 'exit' to quit.")

    try:
        while True:
            question = input("\nAsk an insurance question: ").strip()

            if question.lower() == "exit":
                break

            if not question:
                continue

            try:
                ask_question(question)
            except Exception as e:
                print("Error:", e)

    finally:
        client.close()
