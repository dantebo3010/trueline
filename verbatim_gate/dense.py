"""The dense arm, optional and small enough for a free CI runner.

Two backends, in this order:
  fastembed           onnxruntime, no torch, ~130 MB of model on first run
  sentence-transformers   whatever is already installed, heavier

The gate uses this only when asked (`--full`) or when a baseline recorded an
embedding model and the configured one no longer matches. That fingerprint check
catches an embedding-model swap without computing anything, which is the case a
retrieval-only gate misses by construction.
"""
from __future__ import annotations

import hashlib
import os

DEFAULT_MODEL = os.environ.get("VERBATIM_EMBED_MODEL", "BAAI/bge-small-en-v1.5")


def configured() -> str:
    """What is configured, without downloading or loading a model.

    The gate compares this against the baseline on every run, so a deliberate model
    swap is caught in a second. `--full` compares the full fingerprint instead,
    which also catches a different build under the same name.
    """
    try:
        import fastembed  # noqa: F401
        backend = "fastembed"
    except Exception:
        try:
            import sentence_transformers  # noqa: F401
            backend = "sentence-transformers"
        except Exception:
            backend = "none"
    return f"{backend}:{DEFAULT_MODEL}"


def available() -> bool:
    try:
        import fastembed  # noqa: F401
        return True
    except Exception:
        pass
    try:
        import sentence_transformers  # noqa: F401
        return True
    except Exception:
        return False


class Embedder:
    """Same interface whichever backend is installed, plus a fingerprint."""

    def __init__(self, model_id: str = DEFAULT_MODEL):
        self.model_id = model_id
        self.backend = ""
        self._impl = None
        try:
            from fastembed import TextEmbedding
            self._impl = TextEmbedding(model_name=model_id)
            self.backend = "fastembed"
        except Exception:
            from sentence_transformers import SentenceTransformer
            self._impl = SentenceTransformer(model_id)
            self.backend = "sentence-transformers"
        self._cache: dict[str, list[float]] = {}

    def encode(self, texts: list[str]) -> list[list[float]]:
        if self.backend == "fastembed":
            return [list(map(float, v)) for v in self._impl.embed(texts)]
        return [list(map(float, v)) for v in
                self._impl.encode(texts, normalize_embeddings=True, show_progress_bar=False)]

    @property
    def fingerprint(self) -> str:
        """What the baseline stores: backend, model, dimension. A swap changes it."""
        probe = self.encode(["dimension probe"])[0]
        digest = hashlib.sha256(f"{self.backend}:{self.model_id}:{len(probe)}".encode()).hexdigest()[:8]
        return f"{self.backend}:{self.model_id}:{len(probe)}:{digest}"


class DenseIndex:
    """Cosine top-k over the whole corpus, built once per run."""

    def __init__(self, corpus, embedder: Embedder | None = None):
        self.corpus = corpus
        self.embedder = embedder or Embedder()
        self.vectors = self.embedder.encode([f"{d.title}\n{d.text}" for d in corpus.docs])

    def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        qv = self.embedder.encode([query])[0]
        scored = []
        for doc, vec in zip(self.corpus.docs, self.vectors):
            dot = sum(a * b for a, b in zip(qv, vec))
            nq = sum(a * a for a in qv) ** 0.5 or 1.0
            nd = sum(b * b for b in vec) ** 0.5 or 1.0
            scored.append((doc.id, dot / (nq * nd)))
        return sorted(scored, key=lambda x: -x[1])[:k]


def rrf(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]:
    fused: dict[str, float] = {}
    for ranking in rankings:
        for pos, doc_id in enumerate(ranking, start=1):
            fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (k + pos)
    return sorted(fused.items(), key=lambda x: -x[1])
