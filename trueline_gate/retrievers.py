"""Gate a retriever you already have, instead of the one built in.

The gate scores whatever answers `search(query, k)` and returns `(doc_id, score)` pairs.
That is the whole interface, and it is what the LangChain and LlamaIndex adapters below
produce, so a team can point this at their own index without replacing it.

    trueline gate --folder notes --retriever mymodule:make_retriever

The factory is imported and called once; it may return anything with a `search` method.
Nothing here imports LangChain or LlamaIndex: the adapters take an object and duck-type
it, so neither is a dependency of this package.
"""
from __future__ import annotations

import importlib
from typing import Callable, Protocol


class Retriever(Protocol):
    """What the gate needs from a retriever."""

    def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        ...


def load(spec: str) -> Retriever:
    """Import `module:factory` and call it, or `module:object` and use it as is."""
    if ":" not in spec:
        raise SystemExit(f"--retriever wants module:factory, got {spec!r}")
    module_name, _, attr = spec.partition(":")
    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:
        raise SystemExit(f"cannot import {module_name}: {exc}")
    try:
        target = getattr(module, attr)
    except AttributeError:
        raise SystemExit(f"{module_name} has no {attr!r}")
    obj = target() if callable(target) else target
    if not hasattr(obj, "search"):
        raise SystemExit(f"{spec} returned {type(obj).__name__}, which has no search(query, k)")
    return obj


class CallableRetriever:
    """Wrap a plain function as a retriever, for the smallest possible adapter."""

    def __init__(self, fn: Callable[[str, int], list[tuple[str, float]]]):
        self._fn = fn

    def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        return self._fn(query, k)


def from_langchain(retriever, id_of: Callable[[object], str] | None = None) -> Retriever:
    """Adapt a LangChain retriever (anything with invoke or get_relevant_documents).

    LangChain returns documents, not ids, so the caller supplies the mapping back to the
    ids the corpus uses. Without one, the document's metadata `id` or `source` is used,
    which is what the common loaders set.
    """
    ident = id_of or (lambda doc: str(
        (getattr(doc, "metadata", None) or {}).get("id")
        or (getattr(doc, "metadata", None) or {}).get("source")
        or getattr(doc, "id", "")))

    class _Adapter:
        def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
            if hasattr(retriever, "invoke"):
                docs = retriever.invoke(query)
            else:
                docs = retriever.get_relevant_documents(query)
            out = []
            for rank, doc in enumerate(docs[:k]):
                out.append((ident(doc), float(-rank)))
            return out

    return _Adapter()


def from_llamaindex(retriever, id_of: Callable[[object], str] | None = None) -> Retriever:
    """Adapt a LlamaIndex retriever (anything with retrieve), same id caveat."""

    def default_id(node) -> str:
        for attr in ("id_", "node_id", "ref_doc_id"):
            value = getattr(node, attr, None)
            if value:
                return str(value)
        meta = getattr(node, "metadata", None) or {}
        return str(meta.get("id") or meta.get("file_name") or getattr(node, "text", "")[:40])

    ident = id_of or default_id

    class _Adapter:
        def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
            nodes = retriever.retrieve(query)
            return [(ident(n), float(getattr(n, "score", 0.0) or -rank))
                    for rank, n in enumerate(nodes[:k])]

    return _Adapter()
