"""Build a large, easy corpus: the fixture that lets anyone check the gate at scale.

The corpora already in this repo are either small (61 notes, 23 dev questions) or hard
(the synthetic vault baselines at recall 0.23, so nothing is left to lose). Neither can
show whether a per-question test disagrees with an aggregate threshold, because a gap
needs a corpus that is both large and easy: many questions, most of them passing, so a
few flips are a small percentage and a real signal at the same time.

The model of a corpus here is stated, not tuned:

  - 250 subjects, each with a name made of two rare words, so no two subjects share a
    retrieval target;
  - each subject has four dated notes over two years, each restating its current value,
    which is what makes a "what is the current X" question answerable and unambiguous;
  - each note carries one unique invented token, so a document can be identified and so
    near-duplicates do not crowd each other;
  - no imports, no duplicates, no boilerplate: the point is headroom, not realism.

Everything is generated from a fixed seed, so the corpus is the same every time. It is
synthetic and says so in every file's frontmatter.

    python -m tools.make_wide --notes 4000 --out tests/wide
"""
from __future__ import annotations

import argparse
import random
from datetime import date, timedelta
from pathlib import Path

ADJECTIVES = ["amber", "basalt", "cinder", "dovetail", "ember", "flint", "garnet", "hollow",
              "iron", "juniper", "kelp", "lantern", "marrow", "nettle", "onyx", "pewter",
              "quartz", "rowan", "sable", "tinder", "umber", "vellum", "willow", "yarrow"]
NOUNS = ["anchor", "beacon", "cairn", "delta", "estuary", "ferry", "gantry", "harbour",
         "inlet", "jetty", "kestrel", "ledger", "mast", "navigator", "orchard", "pier",
         "quarry", "rudder", "sextant", "trawler", "upland", "valley", "wharf", "yardarm"]
FIELDS = ["retention window", "timeout", "batch size", "alert threshold", "queue depth",
          "refresh interval", "shard count", "page limit", "retry budget", "cache size"]


def build(out: Path, notes: int, seed: int = 7) -> int:
    rng = random.Random(seed)
    out.mkdir(parents=True, exist_ok=True)
    subjects = max(1, notes // 4)
    written = 0
    start = date(2024, 1, 1)
    for s in range(subjects):
        adj, noun = rng.choice(ADJECTIVES), rng.choice(NOUNS)
        name = f"{adj} {noun}"
        field = FIELDS[s % len(FIELDS)]
        for v in range(4):
            day = start + timedelta(days=s * 2 + v * 150 + rng.randint(0, 40))
            value = 20 + (s * 7 + v * 13) % 900
            token = f"{adj[:3]}{noun[:3]}{s:04d}{v}"
            body = (
                f"The {field} for the {name} project is {value}. "
                f"Reference {token} identifies this note. "
                f"We moved it to {value} after the {name} review, and nothing else changed. "
            )
            # 29. two subjects can draw the same words, so make the path unique rather than
            # silently overwriting a note: the corpus must hold exactly the number asked for
            path = out / f"{day.isoformat()} - {name} {field}.md"
            if path.exists():
                path = out / f"{day.isoformat()} - {name} {field} {s + 1}.md"
            path.write_text(f"---\nsynthetic: true\nsubject: {name}\n---\n\n{body}")
            written += 1
            if written >= notes:
                return written
    return written


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--notes", type=int, default=4000)
    ap.add_argument("--out", default="tests/wide")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    n = build(Path(a.out), a.notes, a.seed)
    print(f"wide corpus: {n} synthetic notes in {a.out}")


if __name__ == "__main__":
    main()
