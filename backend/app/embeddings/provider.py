from __future__ import annotations

import hashlib
import re
from functools import lru_cache
from threading import Lock

import numpy as np

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_\-']*")
WORD_WEIGHT = 1.0
CHAR_WEIGHT = 0.35


class EmbeddingProvider:
    name: str
    dim: int

    def encode(self, texts: list[str]) -> np.ndarray:  # pragma: no cover - interface
        raise NotImplementedError


class HashEmbeddingProvider(EmbeddingProvider):
    """Deterministic signed hashing encoder (no model download, CPU-only).

    It is a real feature-hashing vector space over words and character
    n-grams: semantically/lexically related passages land close together, and
    cosine similarity is meaningful. It is intentionally lightweight for 8 GB
    machines; set EMBEDDING_PROVIDER=sentence-transformers for dense models.
    """

    def __init__(self, dim: int) -> None:
        self.dim = dim
        self.name = f"hash-ngram-{dim}"

    @staticmethod
    def _bucket(token: str, dim: int) -> tuple[int, float]:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "little")
        return value % dim, (1.0 if (value >> 63) & 1 else -1.0)

    def _encode_one(self, text: str) -> np.ndarray:
        vector = np.zeros(self.dim, dtype=np.float32)
        words = TOKEN_RE.findall((text or "").lower())[:4000]
        for word in words:
            bucket, sign = self._bucket("w:" + word, self.dim)
            vector[bucket] += sign * WORD_WEIGHT
            padded = f"#{word}#"
            for size in (3, 4, 5):
                for index in range(max(0, len(padded) - size + 1)):
                    gram = padded[index : index + size]
                    bucket, sign = self._bucket("c:" + gram, self.dim)
                    vector[bucket] += sign * CHAR_WEIGHT
        norm = float(np.linalg.norm(vector))
        if norm > 0:
            vector /= norm
        return vector

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return np.vstack([self._encode_one(text) for text in texts])


class SentenceTransformerProvider(EmbeddingProvider):
    def __init__(self, model_name: str, fallback_dim: int) -> None:
        from sentence_transformers import SentenceTransformer  # type: ignore

        self._model = SentenceTransformer(model_name)
        self.dim = int(self._model.get_sentence_embedding_dimension())
        self.name = model_name
        self._lock = Lock()

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        with self._lock:
            vectors = self._model.encode(
                texts,
                batch_size=settings.embedding_batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        return np.asarray(vectors, dtype=np.float32)


@lru_cache(maxsize=1)
def get_embedder() -> EmbeddingProvider:
    if settings.embedding_provider == "sentence-transformers":
        try:
            provider = SentenceTransformerProvider(settings.embedding_model, settings.embedding_dim)
            logger.info("Using sentence-transformers embeddings: %s (%d dims)", provider.name, provider.dim)
            return provider
        except Exception as exc:  # noqa: BLE001
            logger.warning("Sentence Transformers unavailable (%s); falling back to hashed embeddings.", exc)
    return HashEmbeddingProvider(settings.embedding_dim)


def cosine_similarity(query: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    if matrix.size == 0:
        return np.zeros((0,), dtype=np.float32)
    return matrix @ query
