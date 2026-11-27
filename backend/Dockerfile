# Production Dockerfile for FastAPI + Sentence Transformers + ChromaDB
# Compatible with Hugging Face Spaces (Docker SDK, UID 1000, port 7860) and Render ($PORT)
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ANONYMIZED_TELEMETRY=False \
    TOKENIZERS_PARALLELISM=false \
    PORT=7860

# Install minimal system dependencies for psycopg2 and PyMuPDF
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user (UID 1000 required by Hugging Face Spaces)
RUN useradd -m -u 1000 user

WORKDIR /app

# Install CPU-only PyTorch first to minimize image size and RAM usage
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# Install backend Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download all-MiniLM-L6-v2 into the image so container startup is fast and offline-capable
RUN python -c "from sentence_transformers import SentenceTransformer; m = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2'); m.save('/app/data/models/all-MiniLM-L6-v2')"

# Copy application source and static taxonomy
COPY app ./app
COPY data/skills_taxonomy.json ./data/skills_taxonomy.json

# Create runtime directories and grant ownership to non-root user
RUN mkdir -p /app/uploads /app/data/chroma_db && chown -R user:user /app

USER user
ENV HOME=/home/user

EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
