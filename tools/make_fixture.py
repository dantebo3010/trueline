"""Build a synthetic vault so the pipeline can be tested without real notes.

Everything in here is invented for the fixture. It is deliberately shaped like a
real vault (dated notes, a Keep-style dump, daily notes, a quote, a template) and
it contains the three things the eval cares about: dated contradictions,
near-duplicate notes, and a fact that appears exactly once.

No text from any real vault belongs in this file. It ships in a public repo.
"""
from __future__ import annotations
import random, shutil
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "tests" / "fixture-vault"

NOTES = {
    "Keep/2024-03-24 1341.md": "Training plan: three runs a week, long one on Sunday. I keep restarting this.",
    "Keep/2025-02-08 2307.md": "I do not want to move cities for a job. Staying near family matters more than the title.",
    "Keep/2026-11-30 1902.md": "Actually I would move for the right role. I keep changing my mind about this.",
    "2026-12-06 - On being early.md": "I am always forty minutes early to things I am nervous about. Writing it down so I notice it.",
    "2026-12-13 - The thing I keep coming back to.md":
        "The thing I keep coming back to is that I would rather be slow and right than fast and wrong. "
        "I said it out loud and it sounded like the truest sentence of the month.",
    "Daily/2026-12-14.md": "Read about deployment engineering. Ran in the morning, skipped the evening session.",
    "Daily/2026-12-15.md": "Skipped the run again. Work ran late.",
    "Quotes/Lines worth keeping.md": "> Slow is smooth, smooth is fast. - attributed to nobody in particular",
    "2026-12-16 - Notes on ownership.md":
        "If a tool acts under my name, the result is mine. That is the whole rule and it does not need a second clause.",
    "Templates/journal.md": "# {{date}}\n\n## What happened\n",
}

DUPLICATE_TEXT = ("A second brain should be a workshop, not a warehouse. Notes should link to each other "
                  "rather than sit in folders.")
DUPLICATE_PATHS = ("Keep/2026-12-01 2104.md", "Keep/2026-12-01 2104 copy.md")


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    for rel, text in NOTES.items():
        p = OUT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n", encoding="utf-8")
    for rel in DUPLICATE_PATHS:
        p = OUT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(DUPLICATE_TEXT + "\n", encoding="utf-8")
    # A long, low-value note, to check the token census against something realistic.
    rng = random.Random(7)
    words = "run work note thought plan money family bike office meeting".split()
    filler = " ".join(rng.choice(words) for _ in range(900))
    (OUT / "Keep/2025-06-01 1200.md").write_text("Brain dump. " + filler + "\n", encoding="utf-8")
    print(f"fixture written to {OUT}")


if __name__ == "__main__":
    main()
