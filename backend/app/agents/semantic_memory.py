
"""Local semantic similarity and retrieval helpers for the detective simulator.

Uses Sentence Transformers on the local machine. The model is loaded lazily
and cached for the lifetime of the process; no Gemini/API calls are made here.
"""

from functools import lru_cache
from typing import Any

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
QUESTION_SIMILARITY_THRESHOLD = 0.84

# Mutable internal state. The dictionary itself is constant; its values change.
_STATE: dict[str, Any] = {
    "model": None,
    "load_attempted": False,
    "error": None,
    "warning_printed": False,
}


def _get_model():
    """Load the embedding model once, on first use."""
    if _STATE["load_attempted"]:
        return _STATE["model"]

    _STATE["load_attempted"] = True

    try:
        # Lazy import: avoid loading Sentence Transformers until it is needed.
        from sentence_transformers import SentenceTransformer  # pylint: disable=import-outside-toplevel

        _STATE["model"] = SentenceTransformer(MODEL_NAME)

    except Exception as error:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        # Deliberately catch loading errors so the simulator can use its
        # existing text-similarity fallback instead of crashing.
        _STATE["error"] = error

        if not _STATE["warning_printed"]:
            print(
                "\n[Semantic memory unavailable] Sentence Transformers could "
                "not load its model. The simulator will use its existing "
                "text-similarity fallback for duplicate-question detection. "
                f"Details: {error}\n"
            )
            _STATE["warning_printed"] = True

    return _STATE["model"]


@lru_cache(maxsize=5000)
def _embedding(text: str):
    """Return a normalized sentence embedding, cached by exact input text."""
    model = _get_model()

    if model is None:
        return None

    return model.encode(
        text,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )


def semantic_similarity(first_text: str, second_text: str):
    """Return cosine similarity, or None if the embedding model is unavailable."""
    first_text = " ".join(str(first_text).split())
    second_text = " ".join(str(second_text).split())

    if not first_text or not second_text:
        return None

    first_vector = _embedding(first_text)
    second_vector = _embedding(second_text)

    if first_vector is None or second_vector is None:
        return None

    # Embeddings are normalized, so their dot product is cosine similarity.
    return float(first_vector @ second_vector)


def rank_by_semantic_similarity(query: str, texts: list[str], top_k: int = 3):
    """Return [(original_index, similarity), ...] in descending order."""
    if not query or not texts:
        return []

    if _get_model() is None:
        return []

    clean_query = " ".join(str(query).split())
    clean_texts = [" ".join(str(text).split()) for text in texts]

    query_vector = _embedding(clean_query)

    if query_vector is None:
        return []

    ranked = []

    for index, text in enumerate(clean_texts):
        if not text:
            continue

        vector = _embedding(text)

        if vector is not None:
            similarity = float(query_vector @ vector)
            ranked.append((index, similarity))

    ranked.sort(key=lambda item: item[1], reverse=True)

    return ranked[:max(0, top_k)]


def semantic_model_status():
    """Expose simple diagnostic information for tests and troubleshooting."""
    return {
        "model_name": MODEL_NAME,
        "load_attempted": _STATE["load_attempted"],
        "loaded": _STATE["model"] is not None,
        "error": str(_STATE["error"]) if _STATE["error"] else None,
    }
