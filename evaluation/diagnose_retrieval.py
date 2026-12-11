import httpx
for q in ["What is the maximum medical expense payable per accident under the private car policy?",
          "Does motor insurance cover damage caused by flooding?"]:
    d = httpx.post("http://localhost:8000/query", json={"question": q, "top_k": 10}, timeout=180).json()
    print("\nQ:", q, "\nA:", d["answer"])
    for i, c in enumerate(d["contexts"], 1):
        print(i, "|", c[:90])
