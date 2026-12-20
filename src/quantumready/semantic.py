"""Local sentence embeddings for migration evidence retrieval."""

from functools import lru_cache
from math import isfinite, sqrt
from pathlib import Path
import os
from threading import Lock

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
MIN_SIMILARITY = 0.27
_model_lock = Lock()


class SemanticUnavailable(Exception):
    pass


@lru_cache(maxsize=2)
def _model(cache: str, offline: bool):
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=MODEL_NAME, cache_dir=cache,
                         local_files_only=offline, threads=2)


def _cache_dir() -> str:
    return str(Path(os.environ.get("QR_EMBEDDING_CACHE", "reports/embeddings")).resolve())


@lru_cache(maxsize=2)
def _passage_vectors(cache: str, documents: tuple[str, ...]) -> tuple[tuple[float, ...], ...]:
    model = _model(cache, True)
    return tuple(tuple(vector.tolist()) for vector in model.passage_embed(documents, batch_size=16))


def prepare_model() -> None:
    """Download the configured model through an explicit setup command."""
    try:
        with _model_lock:
            model = _model(_cache_dir(), False)
            next(iter(model.embed(["model preparation"])))
    except Exception:
        raise SemanticUnavailable("Could not prepare embeddings. Check the semantic extra and model download access.") from None


def similarity_scores(question: str, documents: list[str]) -> list[float]:
    if not documents:
        return []
    if len(documents) > 128:
        raise SemanticUnavailable("The corpus exceeds the semantic search limit. Keyword retrieval was used.")
    try:
        with _model_lock:
            cache = _cache_dir()
            model = _model(cache, True)
            query = next(iter(model.query_embed(question))).tolist()
            vectors = _passage_vectors(cache, tuple(document[:4000] for document in documents))
            if len(vectors) != len(documents):
                raise ValueError("Unexpected embedding count.")
            query_norm = sqrt(sum(value * value for value in query))
            scores = []
            for vector in vectors:
                norm = query_norm * sqrt(sum(value * value for value in vector))
                score = sum(a * b for a, b in zip(query, vector, strict=True)) / norm if norm else 0
                scores.append(max(-1.0, min(1.0, score)) if isfinite(score) else 0.0)
            return scores
    except Exception:
        raise SemanticUnavailable("Local embeddings are unavailable. Keyword retrieval was used.") from None
