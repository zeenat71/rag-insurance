FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir fastembed==0.9.1 pypdf qdrant-client
COPY common.py ingest.py ./
CMD ["python", "ingest.py"]
