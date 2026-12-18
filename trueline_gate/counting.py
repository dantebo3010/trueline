"""Counting as a tool, not as retrieval.

An aggregation question has no document to rank: the answer is a number computed over a
set. So compute it. Parse the question into a filter, scan the corpus, return the count.
No ranking, no top-k, no model.
"""
from __future__ import annotations

import re
from pathlib import Path

from .retrieval import Corpus

MONTH = re.compile(r"how many notes did i write in (\d{4})-(\d{2})", re.I)
MENTION = re.compile(r"how many notes mention (.+?)\s*$", re.I)


def mentions(term: str, doc) -> bool:
    """Does this document mention the term? One definition, used everywhere.

    Title and body together, because a note titled after its subject mentions it even when
    the body does not repeat the word. The counting answer and the drift explanation both
    call this, so "N added notes mention it" can never disagree with the count it explains.
    """
    if isinstance(doc, str):
        text = doc
    elif isinstance(doc, dict):
        text = f"{doc.get('title', '')} {doc.get('text', '')}"
    else:                                  # a Doc from the corpus
        text = f"{getattr(doc, 'title', '')} {getattr(doc, 'text', '')}"
    return term.strip().strip("?.").lower() in text.lower()


def answer(corpus: Corpus, question: str) -> tuple[str | None, str]:
    m = MONTH.search(question)
    if m:
        ym = f"{m.group(1)}-{m.group(2)}"
        n = sum(1 for d in corpus.docs if (d.date or "").startswith(ym))
        return str(n), f"count of notes dated {ym}"
    m = MENTION.search(question)
    if m:
        term = m.group(1).strip().strip("?.").lower()
        n = sum(1 for d in corpus.docs if mentions(term, d))   # title and body, as documented
        return str(n), f"count of notes containing {term!r}"
    return None, "question is not a count this tool understands"
