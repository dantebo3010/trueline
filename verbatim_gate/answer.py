"""Answer one question from retrieved evidence, with citations or a refusal.

The prompt is fixed across every arm, so differences in the results belong to
retrieval, not to prompt engineering. That is the whole point of the experiment.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .llm import chat
from .retrieval import Corpus, search

SYSTEM = """You answer questions about one person, using only the notes provided.

Rules:
1. Use only the notes. Never add outside knowledge.
2. Every claim carries a citation in square brackets with the note id, like [d1a2b3c4d5].
3. Quote the person's own words when the question asks what they said or thought.
4. If the notes do not contain the answer, reply exactly: NOT IN NOTES
5. If two notes disagree, prefer the newer one and say that you did.
6. Be short. Two sentences unless the question asks for a list."""


@dataclass
class Answer:
    question: str
    text: str
    cited: list[str]
    refused: bool
    context_ids: list[str]
    prompt_tokens_est: int


def build_context(corpus: Corpus, ids: list[str], max_chars: int = 6000) -> str:
    parts, used = [], 0
    for i in ids:
        d = corpus.by_id.get(i)
        if not d:
            continue
        block = f"[{d.id}] {d.date or 'undated'} - {d.title}\n{d.text}"
        if used + len(block) > max_chars:
            break
        parts.append(block)
        used += len(block)
    return "\n\n".join(parts)


def answer(corpus: Corpus, arm: str, question: str, k: int = 5,
           as_of: str | None = None) -> Answer:
    ranked = search(corpus, arm, question, k=k, as_of=as_of)
    ids = [d for d, _ in ranked]
    context = build_context(corpus, ids)
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Notes:\n{context}\n\nQuestion: {question}"}]
    text = chat(msgs).strip()
    cited = [i for i in ids if i in text]
    return Answer(question=question, text=text, cited=cited,
                  refused=text.strip().upper().startswith("NOT IN NOTES"),
                  context_ids=ids, prompt_tokens_est=len(context) // 4)
