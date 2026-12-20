"""The ceiling tool is a claim about the question sets, so it is checked like one.

docs/ceiling.md says every question a ranking can decide already passes on every corpus in
this repository. That is a strong statement about the benchmark, and it is the kind that goes
stale silently: a change to the question generator, the corpus, or the tokenizer moves it. So
the two corpora with a number in the doc are pinned here, and the structural checks below run
on both.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "demo"


def ceiling(*folders: str) -> list[dict]:
    r = subprocess.run([sys.executable, "-m", "tools.ceiling", "--json",
                        *[f"--folder={f}" for f in folders]],
                       cwd=ROOT, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise AssertionError(f"tools.ceiling failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return json.loads(r.stdout)


class CeilingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        subprocess.run([sys.executable, str(DEMO / "make_demo.py")], check=True,
                       stdout=subprocess.DEVNULL, cwd=ROOT)
        cls.demo, cls.quotes = ceiling(str(DEMO / "corpus-v1"), str(ROOT / "fixtures" / "quotes"))

    def test_the_demo_numbers_are_the_ones_the_page_states(self) -> None:
        self.assertEqual(self.demo["scored"], 27)
        self.assertEqual(self.demo["recall_at_k"], 0.926)
        self.assertEqual(self.demo["tied"], 5)
        self.assertEqual(self.demo["decided"], 22)

    def test_every_question_a_ranking_can_decide_passes_on_the_demo(self) -> None:
        self.assertEqual(self.demo["decided_passed"], self.demo["decided"],
                         "a decidable question is failing, so the demo's recall is no longer "
                         "limited by ties and docs/ceiling.md is wrong")

    def test_the_second_shape_has_no_ties(self) -> None:
        self.assertEqual(self.quotes["tied"], 0)
        self.assertEqual(self.quotes["decided"], self.quotes["scored"])
        self.assertEqual(self.quotes["decided_recall"], 1.0)

    def test_it_scores_only_what_the_lexical_arm_scores(self) -> None:
        # counting and absent questions are not ranked, and the sealed slice is never scored:
        # counting either of them here would put a number on the page that the gate never uses
        for m in (self.demo, self.quotes):
            self.assertEqual(m["scored"], sum(m["by_family"].values()))
            self.assertNotIn("counting", m["by_family"])
            self.assertNotIn("absent", m["by_family"])


if __name__ == "__main__":
    unittest.main()
