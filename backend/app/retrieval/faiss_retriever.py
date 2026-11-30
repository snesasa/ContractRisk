import os
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import json
import logging
from typing import List, Dict, Any, Optional
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

from backend.app.core.config import settings

logger = logging.getLogger(__name__)


class FaissClauseRetriever:
    """
    Semantic retriever over `dataset_examples` using SentenceTransformers + FAISS.
    Persists the FAISS index to `knowledge_base/faiss_index/legal_clauses.index`
    and metadata to `knowledge_base/metadata/clauses_metadata.json`.
    """

    def __init__(
        self,
        index_path: str = settings.FAISS_INDEX_PATH,
        metadata_path: str = settings.METADATA_PATH,
        embedding_model_name: str = settings.EMBEDDING_MODEL_NAME,
    ):
        self.index_path = index_path
        self.metadata_path = metadata_path
        self.embedding_model_name = embedding_model_name
        self._model: Optional[SentenceTransformer] = None
        self._index: Optional[faiss.Index] = None
        self._metadata: List[Dict[str, Any]] = []

    def _get_model(self) -> SentenceTransformer:
        if self._model is None:
            logger.info("Loading embedding model %s...", self.embedding_model_name)
            try:
                self._model = SentenceTransformer(self.embedding_model_name, local_files_only=True)
            except Exception:
                self._model = SentenceTransformer(self.embedding_model_name)
        return self._model

    def is_ready(self) -> bool:
        if self._index is not None and len(self._metadata) > 0:
            return True
        return os.path.exists(self.index_path) and os.path.exists(self.metadata_path)

    def load(self) -> bool:
        if self._index is not None and self._metadata:
            return True
        if not (os.path.exists(self.index_path) and os.path.exists(self.metadata_path)):
            return False
        self._index = faiss.read_index(self.index_path)
        with open(self.metadata_path, "r", encoding="utf-8") as f:
            self._metadata = json.load(f)
        logger.info("Loaded FAISS index (%d vectors) and metadata.", self._index.ntotal)
        return True

    def build_index_from_db(self, db_session, batch_size: int = 256) -> int:
        """
        Query all rows from `dataset_examples`, compute normalized MiniLM embeddings,
        build an IndexFlatIP (cosine similarity) FAISS index, and persist to disk.
        """
        from backend.app.models import DatasetExample

        rows = db_session.query(DatasetExample).all()
        if not rows:
            raise ValueError("dataset_examples table is empty; cannot build FAISS index.")

        texts = [r.clause_text for r in rows]
        metadata = [
            {
                "id": r.id,
                "source_record_id": r.source_record_id,
                "clause_text": r.clause_text,
                "category": r.category,
            }
            for r in rows
        ]

        model = self._get_model()
        logger.info("Encoding %d dataset_examples for FAISS index...", len(texts))
        embeddings = model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=False,
            normalize_embeddings=True,
            convert_to_numpy=True,
        ).astype("float32")

        dim = embeddings.shape[1]
        index = faiss.IndexFlatIP(dim)
        index.add(embeddings)

        os.makedirs(os.path.dirname(self.index_path), exist_ok=True)
        os.makedirs(os.path.dirname(self.metadata_path), exist_ok=True)
        faiss.write_index(index, self.index_path)
        with open(self.metadata_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False)

        self._index = index
        self._metadata = metadata
        logger.info("Built and saved FAISS index with %d vectors (dim=%d).", index.ntotal, dim)
        return index.ntotal

    def search(self, clause_text: str, top_k: int = 5) -> List[Dict[str, Any]]:
        if not clause_text or not clause_text.strip():
            return []

        if not self.load():
            logger.warning("FAISS index not found at %s. Returning empty results.", self.index_path)
            return []

        model = self._get_model()
        query_vec = model.encode(
            [clause_text],
            normalize_embeddings=True,
            convert_to_numpy=True,
        ).astype("float32")

        k = min(top_k, len(self._metadata))
        scores, indices = self._index.search(query_vec, k)

        results: List[Dict[str, Any]] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self._metadata):
                continue
            item = self._metadata[idx]
            results.append({
                "id": item["id"],
                "source_record_id": item.get("source_record_id"),
                "clause_text": item["clause_text"],
                "category": item["category"],
                "similarity_score": round(float(score), 4),
            })
        return results


_retriever_instance: Optional[FaissClauseRetriever] = None


def get_retriever() -> FaissClauseRetriever:
    global _retriever_instance
    if _retriever_instance is None:
        _retriever_instance = FaissClauseRetriever()
    return _retriever_instance
