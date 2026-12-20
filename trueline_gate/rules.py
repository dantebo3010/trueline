"""The prescription library: one rule per mechanism, each with what it is based on.

A tool that guesses a fix is worse than one that says the cause is unclear. So every
rule here declares its basis, and the tool prints it:

  measured     an ablation we ran, with the number and the file it is in
  hypothesis   a plausible fix we have not measured; the tool says so
  protocol     not a retrieval claim at all: what to do when the ground truth moved

Nothing in this table is a claim about someone else's system. The numbers are ours,
while building this tool, and the two that did not work are in here as well. The
ablation runs behind them are not shipped: what a reader can check is the mechanism and the
kind of evidence, not a file of numbers.
"""
from __future__ import annotations

RULES: dict[str, dict] = {
    "counting": {
        "fix": "route counting questions to a scan over the corpus, not to the ranking",
        "basis": "measured",
        "evidence": ("the scanning tool answered 8 of 8 exactly, while the best ranked arm scored "
                     "0.036 recall@5 on the same questions and the gold note was reachable only "
                     "65% of the time at full depth"),
        "source": "measured while building this tool; the ablation runs are not shipped in the repo",
    },
    "near-duplicate dilution": {
        "fix": "dedupe on ingest, keeping the newest copy of a near-identical note",
        "basis": "measured",
        "evidence": ("the ranking-time version of this fix was tried and failed: collapsing "
                     "near-identical threads after ranking did not recover recall, so the fix has "
                     "to happen before indexing"),
        "source": "a negative result from building this tool: collapsing near-identical threads "
                  "after ranking did not recover recall",
    },
    "term flood": {
        "fix": "strip repeated scaffolding before indexing",
        "basis": "measured",
        "evidence": ("stripping chat scaffolding and stopwords moved recall@5 from 0.066 to 0.115 "
                     "on the corpus that had boilerplate in it"),
        "source": "the boilerplate ablation, run while building this tool",
    },
    "tag list": {
        "fix": "exclude index and tag notes from the index, or index their titles separately",
        "basis": "hypothesis",
        "evidence": ("no ablation of ours isolates tag notes. The boilerplate ablation points the same "
                     "way: short documents that repeat the query's terms outrank the notes that use them "
                     "(recall@5 0.066 to 0.115 once the scaffolding was stripped)"),
        "source": "the boilerplate ablation, run while building this tool",
    },
    "recency": {
        "fix": "do not add a reranker without solving recency first",
        "basis": "measured",
        "evidence": ("two thirds of the reranker's misses put an older note on top, 279 days older "
                     "at the median, and showing the date to the cross-encoder did not recover "
                     "recall at all (0.062 to 0.062)"),
        "source": "the reranker ablation, run while building this tool",
    },
    "length": {
        "fix": "chunk long notes before indexing",
        "basis": "measured",
        "evidence": ("on the corpus tools/make_hard.py builds, 100-word windows moved recall@5 "
                     "from 0.50 to 0.72 on the same 40 questions, and the only difference between "
                     "the two runs is where the windows are cut"),
        "source": "python -m tools.chunk_ablation --folder /tmp/hard, reproduced in docs/ceiling.md",
    },
    "answer drift": {
        "fix": "re-baseline deliberately if the new answer is correct; otherwise stop importing copies",
        "basis": "protocol",
        "evidence": ("the expectation moved because the corpus moved. That is a fact about the "
                     "corpus, not about retrieval"),
        "source": "none: this is a rule about when to trust the baseline",
    },
    "note removed": {
        "fix": "restore the note, or retire the question with `trueline init --force`",
        "basis": "protocol",
        "evidence": "the note the question was written from is not in the corpus any more",
        "source": "none",
    },
    "unclear": {
        "fix": "none yet: the cause is not one this tool can name",
        "basis": "protocol",
        "evidence": ("no rule fired. What was checked is printed with the failure, so the next "
                     "step is a measurement, not a guess"),
        "source": "none",
    },
}


def for_mechanism(mechanism: str) -> dict:
    return RULES.get(mechanism, RULES["unclear"])
