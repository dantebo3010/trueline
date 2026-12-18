"""Where the gate stops being usable in CI, measured rather than guessed.

Builds corpora of 1,000 and 10,000 notes, then times the three verbs on each. The
number that matters is the gate, because that is the one that runs on every push.

    python tools/scale_bench.py --sizes 1000 10000
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from verbatim_gate import regress  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK = Path("/tmp/scale-bench")
SUBJECTS = ["the ingest worker", "the query path", "the backfill job", "the pricing service",
            "the dashboard", "the migration", "the writer", "the scheduler", "the export job",
            "the search index", "the cache layer", "the admin console"]
FACTS = [("ingest timeout", "seconds", [30, 45, 60, 90]), ("batch size", "records", [200, 250, 500]),
         ("retry limit", "attempts", [3, 4, 5]), ("cache ttl", "seconds", [300, 600, 900]),
         ("pool size", "connections", [20, 32, 40]), ("page size", "rows", [50, 75, 100])]


WORDS = ("anchor amber basin beacon birch bramble cedar cinder clover cobalt copper coral delta ember "
         "fathom fern flint garnet granite harbor heather hollow indigo ivory jasper juniper kestrel "
         "lagoon lantern lichen linden marble meadow mica moss nectar oak onyx opal orchard pebble "
         "pine quartz quill reed ridge rowan saffron sage slate sorrel spruce summit thistle timber "
         "vale verbena willow yarrow zephyr").split()


def build(root: Path, n: int, seed: int = 5) -> None:
    """Every note carries a unique reference and a unique sentence, so retrieval has
    something to discriminate on. Without that, 1,000 near-identical notes have no
    gold at any rank and the benchmark measures noise."""
    rng = random.Random(seed)
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    for i in range(n):
        subject = SUBJECTS[i % len(SUBJECTS)]
        fact, unit, values = FACTS[i % len(FACTS)]
        value = values[i % len(values)]
        date = f"{2024 + (i % 3)}-{(i % 12) + 1:02d}-{(i % 27) + 1:02d}"
        unique = " ".join(rng.choice(WORDS) for _ in range(5))
        body = (f"The {fact} for {subject} is {value} {unit}. "
                f"Reference REF-{i:06d} covers this change and nothing else. "
                f"The detail that matters here is {unique}, and it appears in no other note. "
                f"I spent the morning reading the query plan for {subject} instead of guessing.")
        (root / f"{date} - {subject} {i}.md").write_text(
            f"---\ndate: {date}\ntitle: {subject} {i}\n---\n\n{body}\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=[1000, 10000])
    ap.add_argument("--sample", type=int, default=0, help="pass --sample N to gate above this size")
    a = ap.parse_args()
    rows = []
    for n in a.sizes:
        corpus = WORK / f"corpus-{n}"
        moved = WORK / f"corpus-{n}-moved"
        build(corpus, n)
        build(moved, n)
        for i in range(50):  # the import: 50 restatements, the same shape as the demo
            src = corpus / f"{2024 + (i % 3)}-{(i % 12) + 1:02d}-{(i % 27) + 1:02d} - {SUBJECTS[i % 12]} {i}.md"
            if src.exists():
                text = src.read_text(encoding="utf-8")
                (moved / f"2026-12-{i % 28 + 1:02d} - restated {i}.md").write_text(text, encoding="utf-8")
        state = WORK / f".state-{n}"
        t0 = time.time()
        init = regress.init(corpus, state=state, force=True, limit=30)
        t_init = time.time() - t0
        t0 = time.time()
        green = regress.gate(corpus, state=state)
        t_gate_green = time.time() - t0
        t0 = time.time()
        red = regress.gate(moved, state=state)
        t_gate_red = time.time() - t0
        t0 = time.time()
        regress.run(corpus, state=state)
        t_run = time.time() - t0
        rows.append({"documents": n, "questions": init["baseline"]["questions"],
                     "init_s": round(t_init, 1), "gate_same_s": round(t_gate_green, 1),
                     "gate_moved_s": round(t_gate_red, 1), "run_s": round(t_run, 1),
                     "gate_failed": red["failed"], "recall_after": red["deltas"]["C"]["after"]})
        print(f"{n:>6} docs  init {t_init:5.1f}s  gate {t_gate_green:5.1f}s / {t_gate_red:5.1f}s  "
              f"run {t_run:5.1f}s  moved: {'FAIL' if red['failed'] else 'quiet'} "
              f"recall {red['deltas']['C']['after']:.2f}")
    Path("/tmp/scale.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
