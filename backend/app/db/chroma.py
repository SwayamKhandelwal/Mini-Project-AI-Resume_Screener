import logging
from typing import Optional
from pathlib import Path
from app.core.config import settings

logger = logging.getLogger(__name__)

_chroma_client = None
_resume_collection = None


def get_chroma_client():
    """
    Returns a persistent ChromaDB client instance using configured storage directory.
    Lazy-loads chromadb to prevent import crashes if dependencies are being initialized.
    """
    global _chroma_client
    if _chroma_client is not None:
        return _chroma_client

    import chromadb

    persist_dir = settings.CHROMA_PERSIST_DIRECTORY
    persist_dir.mkdir(parents=True, exist_ok=True)

    from chromadb.config import Settings as ChromaSettings
    _chroma_client = chromadb.PersistentClient(
        path=str(persist_dir),
        settings=ChromaSettings(anonymized_telemetry=False, is_persistent=True)
    )
    logger.info(f"Initialized ChromaDB persistent client at: {persist_dir}")
    return _chroma_client


def get_resume_collection():
    """
    Returns the 'resume_embeddings' collection configured for cosine similarity.
    """
    global _resume_collection
    if _resume_collection is not None:
        return _resume_collection

    client = get_chroma_client()
    # hnsw:space can be 'cosine', 'l2', or 'ip'. For semantic text embeddings, cosine is standard.
    _resume_collection = client.get_or_create_collection(
        name="resume_embeddings",
        metadata={"hnsw:space": "cosine"},
    )
    return _resume_collection
