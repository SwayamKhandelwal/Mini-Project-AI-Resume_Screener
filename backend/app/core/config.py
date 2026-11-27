import os
from pathlib import Path
from typing import List
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
ENV_PATH = BASE_DIR / ".env"

load_dotenv(dotenv_path=ENV_PATH)

LOCAL_MODEL_DIR = DATA_DIR / "models" / "all-MiniLM-L6-v2"

# Set telemetry & performance flags early before ML imports
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
# Only force offline mode when local model weights are already cached on disk
if LOCAL_MODEL_DIR.exists():
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")


def _normalize_database_url(raw_url: str) -> str:
    """Normalize Neon / Render PostgreSQL URLs for SQLAlchemy + psycopg2."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg2://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


def _parse_cors_origins(raw_origins: str) -> List[str]:
    origins = [o.strip().rstrip("/") for o in raw_origins.split(",") if o.strip()]
    return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]


class Settings:
    PROJECT_NAME: str = "AI-Based Resume Screening & Job Matching"
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    API_V1_STR: str = "/api"

    # Database: defaults to local SQLite if DATABASE_URL is not set.
    # In production, set DATABASE_URL to your managed PostgreSQL connection string (e.g., Neon).
    DATABASE_URL: str = _normalize_database_url(
        os.getenv("DATABASE_URL") or f"sqlite:///{DATA_DIR / 'local_screener.db'}"
    )

    # CORS: comma-separated list of allowed frontend origins
    CORS_ORIGINS: List[str] = _parse_cors_origins(
        os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    )

    # Optional API keys
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")

    # File Upload settings (point UPLOAD_DIR to a mounted persistent volume in production, e.g. /var/data/uploads)
    UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))
    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "10"))
    ALLOWED_EXTENSIONS: set = {".pdf"}
    ALLOWED_CONTENT_TYPES: set = {"application/pdf", "application/x-pdf"}

    # Vector Store & Embedding settings (point CHROMA_PERSIST_DIRECTORY to a mounted persistent volume, e.g. /var/data/chroma_db)
    CHROMA_PERSIST_DIRECTORY: Path = Path(
        os.getenv("CHROMA_PERSIST_DIRECTORY", str(DATA_DIR / "chroma_db"))
    )
    LOCAL_MODEL_DIR: Path = LOCAL_MODEL_DIR
    # Embedding backend: "auto" (uses sentence_transformers if installed else onnx), "onnx" (low RAM, Render Free), or "sentence_transformers"
    EMBEDDING_BACKEND: str = os.getenv("EMBEDDING_BACKEND", "auto").strip().lower()
    EMBEDDING_MODEL_NAME: str = os.getenv(
        "EMBEDDING_MODEL_NAME",
        str(LOCAL_MODEL_DIR) if LOCAL_MODEL_DIR.exists() else "sentence-transformers/all-MiniLM-L6-v2",
    )
    SKILLS_TAXONOMY_PATH: Path = DATA_DIR / "skills_taxonomy.json"

    # Matching weights
    DEFAULT_WEIGHT_SEMANTIC: float = float(os.getenv("DEFAULT_WEIGHT_SEMANTIC", "0.40"))
    DEFAULT_WEIGHT_SKILLS: float = float(os.getenv("DEFAULT_WEIGHT_SKILLS", "0.60"))
    DEFAULT_WEIGHT_EXPERIENCE: float = float(os.getenv("DEFAULT_WEIGHT_EXPERIENCE", "0.0"))
    DEFAULT_WEIGHT_EDUCATION: float = float(os.getenv("DEFAULT_WEIGHT_EDUCATION", "0.0"))


settings = Settings()

# Ensure runtime directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
settings.CHROMA_PERSIST_DIRECTORY.mkdir(parents=True, exist_ok=True)
