"""Arms F and G: the model drives retrieval instead of receiving it.

F  agentic_grep   filesystem tools: ls, find, grep, cat
G  agentic_index  the index as one tool: search, then cat

Both are the same loop with a different toolset, which is the point: the
difference between them is the interface, not the agent.

The protocol is line-based rather than JSON function calling, because a 2B model
on a CPU drops JSON schemas about a third of the time. Two verbs are enough:

    TOOL: grep deposit
    TOOL: cat d1a2b3c4d5
    FINAL: <answer, with [doc-id] citations, or NOT IN NOTES>

Every turn is logged, so the cost of an interface is measured, not asserted.

    python -m verbatim_gate.agentic --arm G --corpus corpus --questions evals/questions.yaml --limit 5
    python -m verbatim_gate.agentic --arm F --policy scripted   # no model needed, tests the plumbing
"""
from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from .llm import chat
from .retrieval import AGENTIC_INDEX, Corpus, search as index_search

SYSTEM_BASE = """You are answering a question about one person using their own notes.

You have tools. On each turn reply with exactly one line:
{tools}
  FINAL: <answer>

Rules for FINAL:
- Use only what you read. Cite every claim with [doc id].
- Quote the person's own words when asked what they said.
- If the notes do not contain it, reply exactly: FINAL: NOT IN NOTES
- If two notes disagree, prefer the newer one and say so.
- Be short."""

TOOL_DOCS = {
    "G": "  TOOL: search <words>        ranked notes from the index\n  TOOL: cat <doc id>          read one note in full\n  TOOL: count <phrase>        count notes matching a filter, for how-many questions",
    "F": "  TOOL: grep <pattern>        exact text match across all notes\n  TOOL: ls <source>           list note ids for a source, e.g. keep, journal, daily\n  TOOL: cat <doc id>          read one note in full\n  TOOL: count <phrase>        count notes matching a filter, for how-many questions",
}


def system_prompt(arm: str) -> str:
    return SYSTEM_BASE.format(tools=TOOL_DOCS[arm])

TOOL_LINE = re.compile(r"^\s*TOOL:\s*(\w+)\s*(.*)$", re.I)
FINAL_LINE = re.compile(r"^\s*FINAL:\s*(.*)$", re.I | re.S)


@dataclass
class Trace:
    question: str
    arm: str
    turns: list[dict] = field(default_factory=list)
    text: str = ""
    refused: bool = False
    docs_read: list[str] = field(default_factory=list)
    seconds: float = 0.0
    chars_read: int = 0

    def as_dict(self) -> dict:
        return {"question": self.question, "arm": self.arm, "turns": self.turns,
                "text": self.text, "refused": self.refused, "docs_read": self.docs_read,
                "seconds": round(self.seconds, 2), "chars_read": self.chars_read,
                "n_turns": len(self.turns)}


class Tools:
    """The two tool sets, sharing one implementation."""

    def __init__(self, corpus: Corpus, arm: str, max_chars: int = 1800):
        self.corpus = corpus
        self.arm = arm
        self.max_chars = max_chars

    def names(self) -> set[str]:
        return {"search", "grep", "cat", "count"} if self.arm == "G" else {"ls", "grep", "cat", "count"}

    def run(self, name: str, arg: str) -> tuple[str, list[str]]:
        if name not in self.names():
            return f"no such tool for this arm: {name}. available: {sorted(self.names())}", []
        if name == "search":
            hits = index_search(self.corpus, AGENTIC_INDEX, arg, k=5)
            ids = [d for d, _ in hits]
            body = "\n".join(f"[{i}] {self.corpus.by_id[i].date or 'undated'} {self.corpus.by_id[i].title[:80]}"
                             for i in ids)
            return body or "no results", ids
        if name == "ls":
            src = arg.strip().lower()
            docs = [d for d in self.corpus.docs if not src or d.source == src]
            ids = [d.id for d in docs[:40]]
            body = "\n".join(f"[{d.id}] {d.date or 'undated'} {d.title[:70]}" for d in docs[:40])
            return body or "nothing", ids
        if name == "grep":
            pat = arg.strip()
            if not pat:
                return "grep needs a pattern", []
            rx = re.compile(re.escape(pat), re.I)
            hits, ids = [], []
            for d in self.corpus.docs:
                if rx.search(d.text) or rx.search(d.title):
                    ids.append(d.id)
                    line = next((l for l in d.text.splitlines() if rx.search(l)), "")
                    hits.append(f"[{d.id}] {d.date or 'undated'} {line[:120]}")
                if len(hits) >= 10:
                    break
            return ("\n".join(hits) or f"no match for {pat!r}"), ids
        if name == "count":
            from .counting import answer as count_answer
            n, how = count_answer(self.corpus, arg or "count")
            return (f"count = {n} ({how})" if n is not None else how), []
        if name == "cat":
            doc_id = arg.strip().split()[0] if arg.strip() else ""
            d = self.corpus.by_id.get(doc_id)
            if not d:
                return f"no document {doc_id!r}; use ls or search first", []
            return f"[{d.id}] {d.date or 'undated'} - {d.title}\n{d.text[: self.max_chars]}", [d.id]
        return "unknown tool", []


def scripted_policy(question: str, tools: Tools) -> list[tuple[str, str]]:
    """A policy with no model in it, for testing the loop and the tools.

    It does what a careful reader would do with these tools: grep for the
    question's rarest word, then read the best-looking hit.
    """
    words = [w for w in re.findall(r"[a-zA-Z]{4,}", question) if w.lower() not in
             {"what", "when", "where", "which", "does", "have", "about", "think", "there"}]
    plan = []
    for w in words[:2]:
        plan.append(("grep", w))
    plan.append(("cat", "__from_last_grep__"))
    return plan


def run_one(corpus: Corpus, arm: str, question: str, policy: str = "llm",
            max_turns: int = 6) -> Trace:
    tools = Tools(corpus, arm)
    trace = Trace(question=question, arm=arm)
    started = time.time()

    if policy == "scripted":
        plan = scripted_policy(question, tools)
        last_ids: list[str] = []
        for name, arg in plan:
            if arg == "__from_last_grep__":
                if not last_ids:
                    break
                arg = last_ids[0]
            obs, ids = tools.run(name, arg)
            trace.turns.append({"action": name, "arg": arg, "obs_ids": ids, "chars": len(obs)})
            trace.chars_read += len(obs)
            for i in ids:
                if i not in trace.docs_read:
                    trace.docs_read.append(i)
            if name == "grep":
                last_ids = ids
        if not trace.docs_read:
            trace.text, trace.refused = "NOT IN NOTES", True
        else:
            best = corpus.by_id[trace.docs_read[0]]
            trace.text = f"[{best.id}] {best.text[:300]}"
        trace.seconds = time.time() - started
        return trace

    messages = [{"role": "system", "content": system_prompt(arm)},
                {"role": "user", "content": f"Question: {question}"}]
    for _ in range(max_turns):
        reply = chat(messages, max_tokens=300)
        final = FINAL_LINE.search(reply)
        if final:
            trace.text = final.group(1).strip()
            trace.refused = trace.text.upper().startswith("NOT IN NOTES")
            trace.turns.append({"action": "final", "chars": len(trace.text)})
            break
        tool = TOOL_LINE.search(reply)
        if not tool:
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": "Reply with one TOOL: line or one FINAL: line."})
            trace.turns.append({"action": "unparsed", "chars": len(reply)})
            continue
        name, arg = tool.group(1).lower(), tool.group(2).strip()
        obs, ids = tools.run(name, arg)
        trace.turns.append({"action": name, "arg": arg, "obs_ids": ids, "chars": len(obs)})
        trace.chars_read += len(obs)
        for i in ids:
            if i not in trace.docs_read:
                trace.docs_read.append(i)
        messages.append({"role": "assistant", "content": reply})
        messages.append({"role": "user", "content": f"Observation:\n{obs}"})
    else:
        trace.text, trace.refused = "NOT IN NOTES", True  # ran out of turns: no answer
        trace.turns.append({"action": "cap", "chars": 0})

    trace.seconds = time.time() - started
    return trace


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus")
    ap.add_argument("--questions", default="evals/questions.yaml")
    ap.add_argument("--arm", default="G", choices=["F", "G"])
    ap.add_argument("--policy", default="llm", choices=["llm", "scripted"])
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--family", default=None, help="only questions of this family")
    ap.add_argument("--max-turns", type=int, default=6)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    from .eval import parse_questions
    qs = [q for q in parse_questions(Path(a.questions)) if q.get("question", "").strip()]
    if a.family:
        qs = [q for q in qs if q.get("family") == a.family]
    corpus = Corpus(a.corpus)
    traces = []
    for q in qs[: a.limit]:
        t = run_one(corpus, a.arm, q["question"], a.policy, a.max_turns)
        traces.append(t.as_dict())
        print(f"{q['id']}  turns={len(t.turns):2d}  docs={len(t.docs_read):2d}  "
              f"secs={t.seconds:6.1f}  refused={t.refused}  {q['question'][:50]}")
    out = Path(a.out or f"results/agentic-{a.arm}-{a.policy}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(traces, indent=2), encoding="utf-8")
    print(f"written: {out}")


if __name__ == "__main__":
    main()
