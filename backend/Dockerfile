# Lightweight Production Dockerfile for Render Free Tier (512 MB RAM, $0/month)
# Uses ONNX Runtime all-MiniLM-L6-v2 (~150 MB RAM, no PyTorch required)
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ANONYMIZED_TELEMETRY=False \
    TOKENIZERS_PARALLELISM=false \
    EMBEDDING_BACKEND=onnx \
    PORT=8000

# Install minimal system dependencies for psycopg2
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install lightweight dependencies (no PyTorch -> fits comfortably in Render Free 512 MB RAM)
COPY requirements-render.txt .
RUN pip install --no-cache-dir -r requirements-render.txt

# Pre-download the ~80 MB quantized ONNX all-MiniLM-L6-v2 model at build time
RUN python -c "from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2; ef = ONNXMiniLM_L6_V2(); ef(['warmup'])"

# Copy application source and static taxonomy
COPY app ./app
COPY data/skills_taxonomy.json ./data/skills_taxonomy.json

# Create default runtime directories
RUN mkdir -p /app/uploads /app/data/chroma_db

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
