"""Embedding providers: Sentence Transformers (optional) and local token-hash fallback."""

import hashlib
import math
import re
from abc import ABC, abstractmethod
from collections import Counter

from app.core.config import Settings, get_settings

_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
        "in", "is", "it", "of", "on", "or", "that", "the", "this", "to", "with",
    }
)


class EmbeddingProvider(ABC):
    @property
    @abstractmethod
    def dimension(self) -> int:
        """Vector dimensionality."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Short identifier."""

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate L2-normalized dense embeddings for a batch of texts."""


class TokenHashEmbedder(EmbeddingProvider):
    """Lightweight offline dense embedder using signed hashed unigrams and bigrams.

    Intended for fast CPU-only development and deterministic tests without downloading
    PyTorch/SentenceTransformer weights. Switch EMBEDDING_PROVIDER=sentence_transformers
    with the `[embeddings]` extra installed for neural semantic embeddings.
    """

    def __init__(self, dim: int = 384) -> None:
        self._dim = dim

    @property
    def dimension(self) -> int:
        return self._dim

    @property
    def provider_name(self) -> str:
        return "token_hash"

    def _embed_one(self, text: str) -> list[float]:
        tokens = [
            tok for tok in _TOKEN_RE.findall(text.lower()) if tok not in _STOPWORDS and len(tok) > 1
        ]
        features: Counter[str] = Counter(tokens)
        for i in range(len(tokens) - 1):
            features[f"{tokens[i]}_{tokens[i + 1]}"] += 1

        vec = [0.0] * self._dim
        if not features:
            return vec

        for feat, count in features.items():
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % self._dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign * (1.0 + math.log(count))

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]


class SentenceTransformerEmbedder(EmbeddingProvider):
    """Neural embedding provider backed by sentence-transformers."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is not installed. "
                "Install optional extra '[embeddings]' or set EMBEDDING_PROVIDER=token_hash."
            ) from exc
        self._model = SentenceTransformer(model_name)
        self._dim = int(self._model.get_sentence_embedding_dimension())

    @property
    def dimension(self) -> int:
        return self._dim

    @property
    def provider_name(self) -> str:
        return "sentence_transformers"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True)
        return [vec.tolist() for vec in vectors]


def get_embedding_provider(settings: Settings | None = None) -> EmbeddingProvider:
    cfg = settings or get_settings()
    if cfg.embedding_provider == "sentence_transformers":
        return SentenceTransformerEmbedder(cfg.embedding_model)
    return TokenHashEmbedder(dim=384)
