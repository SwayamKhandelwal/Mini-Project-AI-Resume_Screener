import logging
import re
from typing import Dict, List, Optional, Any
from sqlalchemy.orm import Session
from app.core.config import settings
from app.db.chroma import get_resume_collection

logger = logging.getLogger(__name__)

_model_instance = None
_model_backend = None
EMBEDDING_DIMENSION = 384  # Dimension for all-MiniLM-L6-v2


def get_embedding_model():
    """
    Lazy-loads and caches the 384-dim all-MiniLM-L6-v2 embedding model.
    Supports:
      - 'onnx': Lightweight ONNXMiniLM_L6_V2 (no PyTorch; fits in 512 MB RAM on Render Free Tier)
      - 'sentence_transformers': PyTorch SentenceTransformer
      - 'auto': Uses SentenceTransformer if installed, otherwise falls back to ONNXMiniLM_L6_V2
    """
    global _model_instance, _model_backend
    if _model_instance is not None:
        return _model_instance, _model_backend

    preferred = settings.EMBEDDING_BACKEND

    if preferred in ("auto", "sentence_transformers"):
        try:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading SentenceTransformer embedding model: %s", settings.EMBEDDING_MODEL_NAME)
            _model_instance = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
            _model_backend = "sentence_transformers"
            return _model_instance, _model_backend
        except ImportError:
            if preferred == "sentence_transformers":
                raise
            logger.info("sentence-transformers not installed; falling back to lightweight ONNXMiniLM_L6_V2.")

    from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

    logger.info("Loading lightweight ONNXMiniLM_L6_V2 embedding model (384-dim).")
    _model_instance = ONNXMiniLM_L6_V2()
    _model_backend = "onnx"
    return _model_instance, _model_backend


class VectorService:
    """
    Vector Service providing persistent embedding storage and semantic search
    using Sentence Transformers (all-MiniLM-L6-v2) and ChromaDB.
    """

    def __init__(self):
        self._collection = None

    @property
    def collection(self):
        if self._collection is None:
            self._collection = get_resume_collection()
        return self._collection

    @staticmethod
    def normalize_text(text: Optional[str]) -> str:
        """
        Normalizes text by removing excessive whitespace, null bytes,
        and collapsing multiple spaces/newlines.
        """
        if not text:
            return ""
        # Remove null characters and replace multiple whitespaces with single space
        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    def generate_embedding(self, text: str) -> List[float]:
        """
        Generates a 384-dimensional dense vector for the given text.
        Handles empty text gracefully by returning a zero vector.
        """
        norm_text = self.normalize_text(text)
        if not norm_text:
            return [0.0] * EMBEDDING_DIMENSION

        model, backend = get_embedding_model()
        if backend == "onnx":
            vector = model([norm_text])[0]
            return vector.tolist() if hasattr(vector, "tolist") else [float(x) for x in vector]

        vector = model.encode(norm_text, convert_to_numpy=True, show_progress_bar=False)
        return vector.tolist()

    def upsert_candidate_resume(
        self,
        candidate_id: int,
        text: Optional[str],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Generates and stores the vector embedding for a candidate's resume text
        in ChromaDB with deterministic ID 'candidate_{candidate_id}'.
        """
        norm_text = self.normalize_text(text)
        if not norm_text:
            logger.warning(f"Candidate {candidate_id} has empty extracted text. Skipping vector upsert.")
            return False

        embedding = self.generate_embedding(norm_text)
        doc_id = f"candidate_{candidate_id}"

        meta = {
            "candidate_id": int(candidate_id),
            "doc_length": len(norm_text),
        }
        if metadata:
            for k, v in metadata.items():
                if isinstance(v, (str, int, float, bool)):
                    meta[k] = v

        try:
            self.collection.upsert(
                ids=[doc_id],
                embeddings=[embedding],
                documents=[norm_text[:4000]],  # Store first 4000 chars for preview/inspection
                metadatas=[meta],
            )
            logger.info(f"Successfully upserted embedding for candidate ID: {candidate_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to upsert embedding for candidate {candidate_id}: {e}")
            raise e

    def get_candidate_embedding(self, candidate_id: int) -> Optional[List[float]]:
        """
        Retrieves the existing embedding for a candidate if stored in ChromaDB.
        """
        doc_id = f"candidate_{candidate_id}"
        try:
            res = self.collection.get(ids=[doc_id], include=["embeddings"])
            embeddings = res.get("embeddings") if res else None
            if embeddings is not None and len(embeddings) > 0:
                emb = embeddings[0]
                return emb.tolist() if hasattr(emb, "tolist") else list(emb)
        except Exception as e:
            logger.error("Error fetching embedding for candidate_id=%s: %s", candidate_id, e)
        return None

    def query_similarity_scores(
        self,
        query_text: str,
        candidate_ids: Optional[List[int]] = None,
        top_k: int = 100,
    ) -> Dict[int, float]:
        """
        Queries ChromaDB using the job description or query text and returns
        a dictionary mapping candidate_id to a cosine similarity score (0.0 to 100.0).

        ChromaDB cosine distance d is in [0, 2].
        Cosine similarity = 1.0 - d (clamped between 0.0 and 1.0).
        Score = similarity * 100.0.
        """
        norm_query = self.normalize_text(query_text)
        if not norm_query:
            return {}

        query_embedding = self.generate_embedding(norm_query)

        # Build where filter if candidate_ids specified
        where_filter = None
        if candidate_ids is not None:
            if len(candidate_ids) == 0:
                return {}
            elif len(candidate_ids) == 1:
                where_filter = {"candidate_id": int(candidate_ids[0])}
            else:
                where_filter = {"candidate_id": {"$in": [int(cid) for cid in candidate_ids]}}

        try:
            total_items = self.collection.count()
            if total_items == 0:
                return {}

            n_results = min(top_k, total_items)
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=n_results,
                where=where_filter,
                include=["metadatas", "distances"],
            )

            scores: Dict[int, float] = {}
            if results and results.get("metadatas") and results.get("distances"):
                metas = results["metadatas"][0]
                distances = results["distances"][0]

                for meta, distance in zip(metas, distances):
                    cand_id = meta.get("candidate_id")
                    if cand_id is not None:
                        # Cosine distance to similarity percentage
                        # d can theoretically be slightly negative or > 2 due to floating point inaccuracies
                        clamped_distance = max(0.0, min(2.0, float(distance)))
                        similarity = max(0.0, min(1.0, 1.0 - clamped_distance))
                        scores[int(cand_id)] = round(similarity * 100.0, 2)

            return scores
        except Exception as e:
            logger.error(f"Error querying ChromaDB: {e}")
            return {}

    def delete_candidate_embedding(self, candidate_id: int) -> bool:
        """
        Deletes the stored vector embedding for a candidate from ChromaDB if it exists.
        """
        doc_id = f"candidate_{candidate_id}"
        try:
            self.collection.delete(ids=[doc_id])
            logger.info("Deleted vector embedding for candidate_id=%s", candidate_id)
            return True
        except Exception as e:
            logger.warning("Failed to delete embedding for candidate_id=%s: %s", candidate_id, e)
            return False

    def reindex_all_resumes(self, db: Session) -> Dict[str, int]:
        """
        Reindexes all candidate resumes currently in the database into ChromaDB,
        prunes stale vectors for candidates that no longer exist, and extracts/stores skills.
        """
        from app.models.db_models import Candidate
        from app.services.skill_extractor import skill_extractor

        candidates = db.query(Candidate).all()
        valid_doc_ids = {f"candidate_{c.id}" for c in candidates}

        # Prune stale vectors in ChromaDB whose candidate no longer exists in the DB
        try:
            existing_store = self.collection.get(include=[])
            stored_ids = existing_store.get("ids") or []
            stale_ids = [doc_id for doc_id in stored_ids if doc_id not in valid_doc_ids]
            if stale_ids:
                self.collection.delete(ids=stale_ids)
                logger.info("Pruned %s stale vectors from ChromaDB.", len(stale_ids))
        except Exception as e:
            logger.warning("Could not prune stale ChromaDB vectors during reindex: %s", e)

        indexed_count = 0
        skills_extracted_count = 0

        for cand in candidates:
            if cand.extracted_text and cand.extracted_text.strip():
                # Upsert embedding
                success = self.upsert_candidate_resume(
                    candidate_id=cand.id,
                    text=cand.extracted_text,
                    metadata={"name": cand.name or "", "email": cand.email or ""},
                )
                if success:
                    indexed_count += 1

                # Extract and store skills
                skills = skill_extractor.extract_skills(cand.extracted_text)
                if skills:
                    skill_extractor.save_candidate_skills(db, cand.id, skills)
                    skills_extracted_count += 1

        return {
            "total_candidates": len(candidates),
            "resumes_indexed": indexed_count,
            "candidates_with_skills_extracted": skills_extracted_count,
        }


# Global singleton instance
vector_service = VectorService()
