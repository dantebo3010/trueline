"""The seven retrieval interfaces, behind one interface.

Every arm takes (query, k, as_of) and returns [(doc_id, score)], so the eval
harness never needs to know which arm it is talking to. That is what makes the
comparison honest: same corpus, same questions, same k, same answer model.

Arms:
  A full_context     every document, no ranking (the baseline people forget)
  B dense            one embedding model, cosine top-k
  C bm25             lexical only
  D hybrid           BM25 + dense, reciprocal rank fusion
  E hybrid_time      hybrid, cross-encoder rerank, recency-aware
  F agentic_grep     filesystem tools in a loop (needs an answer model)
  G agentic_index    the index exposed as a tool (needs an answer model)
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .bm25 import BM25

EMBED_MODEL = os.environ.get("TRUELINE_EMBED_MODEL", "BAAI/bge-small-en-v1.5")
# Which index the agentic arm calls as a tool. C works on any machine; D needs embeddings.
AGENTIC_INDEX = os.environ.get("TRUELINE_AGENTIC_INDEX", "C")
RERANK_MODEL = os.environ.get("TRUELINE_RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")


@dataclass
class Doc:
    id: str
    text: str
    date: str | None
    source: str
    title: str
    path: str


class Corpus:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.docs: list[Doc] = []
        with (self.path / "documents.jsonl").open(encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    r = json.loads(line)
                    self.docs.append(Doc(r["id"], r["text"], r.get("date"), r["source"], r["title"], r["path"]))
        self.by_id = {d.id: d for d in self.docs}
        self._bm25 = None
        self._emb = None
        self._rerank = None

    # -- lazy singletons, so a BM25-only run never loads a model ------------
    @property
    def bm25(self) -> BM25:
        if self._bm25 is None:
            self._bm25 = BM25({d.id: f"{d.title}\n{d.text}" for d in self.docs})
        return self._bm25

    @property
    def embedder(self):
        if self._emb is None:
            from sentence_transformers import SentenceTransformer  # local import: optional dep
            self._emb = SentenceTransformer(EMBED_MODEL)
        return self._emb

    @property
    def reranker(self):
        if self._rerank is None:
            from sentence_transformers import CrossEncoder
            self._rerank = CrossEncoder(RERANK_MODEL)
        return self._rerank

    def vectors(self):
        import numpy as np
        if not hasattr(self, "_vecs"):
            texts = [f"{d.title}\n{d.text}" for d in self.docs]
            self._vecs = self.embedder.encode(texts, normalize_embeddings=True, batch_size=32,
                                              show_progress_bar=False)
            self._vec_np = np.asarray(self._vecs, dtype="float32")
        return self._vec_np


def _rank(scores: list[tuple[str, float]], k: int) -> list[tuple[str, float]]:
    return sorted(((i, s) for i, s in scores if s > 0), key=lambda x: -x[1])[:k]


def rrf(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]:
    """Reciprocal rank fusion, the standard k=60 form."""
    fused: dict[str, float] = {}
    for ranking in rankings:
        for pos, doc_id in enumerate(ranking, start=1):
            fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (k + pos)
    return sorted(fused.items(), key=lambda x: -x[1])


def chunks(corpus: Corpus, size: int) -> list[tuple[str, str]]:
    """Split every document into word windows, keeping the parent id.

    size=0 means whole documents, which is what every earlier number used. Chunking
    exists so the rules can be checked against a different segmentation instead of
    one convenient choice.
    """
    out = []
    for d in corpus.docs:
        if size <= 0:
            out.append((d.id, d.text))
            continue
        words = d.text.split()
        for i in range(0, max(1, len(words)), size):
            piece = " ".join(words[i:i + size])
            if len(piece) > 40:
                out.append((d.id, piece))
    return out


def collapse_threads(corpus: Corpus, ranked: list[tuple[str, float]],
                     threshold: float = 0.5) -> list[tuple[str, float]]:
    """Keep one representative per near-identical group, the newest one.

    A personal vault restates the same belief every few months. Neither BM25, nor
    dense retrieval, nor a cross-encoder knows those notes are the same belief at
    different dates, so all three return the whole thread and the oldest wording
    can win. Collapsing the thread and keeping its newest member is the cheapest
    fix that targets that failure directly.
    """
    kept: list[tuple[str, float]] = []
    kept_shingles: list[set[str]] = []
    for doc_id, score in ranked:
        d = corpus.by_id.get(doc_id)
        if not d:
            continue
        sh = {w for w in d.text.lower().split() if len(w) > 2}
        dup = False
        for i, prev in enumerate(kept_shingles):
            inter = len(sh & prev)
            if inter and inter / len(sh | prev) >= threshold:
                # same thread: keep whichever is newer, tie-break on score
                other = corpus.by_id[kept[i][0]]
                if (d.date or "") > (other.date or ""):
                    kept[i] = (doc_id, score)
                    kept_shingles[i] = sh
                dup = True
                break
        if not dup:
            kept.append((doc_id, score))
            kept_shingles.append(sh)
    return sorted(kept, key=lambda x: -x[1])


def age_days(doc_date: str | None, as_of: str | None) -> float:
    if not doc_date or not as_of:
        return 0.0
    try:
        return max(0.0, (date.fromisoformat(as_of) - date.fromisoformat(doc_date)).days)
    except ValueError:
        return 0.0


def search(corpus: Corpus, arm: str, query: str, k: int = 10, as_of: str | None = None,
           half_life_days: float = 180.0, recency: float = 0.0) -> list[tuple[str, float]]:
    """arm "E" is hybrid + rerank. arm "E+" adds recency weighting.

    recency is a separate arm on purpose: time decay helps a question about what
    someone thinks now, and hurts a question about what they wrote two years ago.
    Reporting them together hides that.
    """
    if arm == "A":
        # No ranking: the whole corpus is the context. Reported as "all docs, truncated to k"
        # so recall is directly comparable; the answer side sees the full text.
        return [(d.id, 1.0) for d in corpus.docs[:k]]

    if arm == "C":
        return corpus.bm25.search(query, k)

    if arm == "B":
        import numpy as np
        qv = corpus.embedder.encode([query], normalize_embeddings=True)[0]
        sims = corpus.vectors() @ np.asarray(qv, dtype="float32")
        order = sims.argsort()[::-1][:k]
        return [(corpus.docs[i].id, float(sims[i])) for i in order]

    if arm == "D":
        lexical = [i for i, _ in corpus.bm25.search(query, 50)]
        import numpy as np
        qv = corpus.embedder.encode([query], normalize_embeddings=True)[0]
        sims = corpus.vectors() @ np.asarray(qv, dtype="float32")
        dense = [corpus.docs[i].id for i in sims.argsort()[::-1][:50]]
        return rrf([lexical, dense])[:k]

    if arm in {"E", "E+"}:
        base = [i for i, _ in search(corpus, "D", query, 50)]
        pairs = [(query, f"{corpus.by_id[i].title}\n{corpus.by_id[i].text}") for i in base]
        if not pairs:
            return []
        ce = corpus.reranker.predict(pairs)
        scored = []
        for doc_id, raw in zip(base, ce):
            # Cross-encoder outputs are logits, so they run negative and a "score > 0"
            # filter would silently drop most of the list. Squash to [0, 1] first, then
            # apply the recency weight as a multiplier that can never reach zero.
            s = 1.0 / (1.0 + math.exp(-float(raw)))
            weight = 1.0
            if arm == "E+":
                decay = math.exp(-math.log(2) * age_days(corpus.by_id[doc_id].date, as_of) / half_life_days)
                weight = (1.0 - recency) + recency * decay
            scored.append((doc_id, s * weight))
        ranked = sorted(scored, key=lambda x: -x[1])
        if arm == "E+":
            ranked = collapse_threads(corpus, ranked, threshold=0.5)
        return ranked[:k]

    if arm in {"F", "G"}:
        raise NotImplementedError(
            f"arm {arm} needs an answer model; run it with `python -m trueline_gate.agentic --arm {arm}` "
            "once the local model is installed (see docs/decisions.md)"
        )

    raise ValueError(f"unknown arm {arm!r}; expected one of A B C D E F G")
