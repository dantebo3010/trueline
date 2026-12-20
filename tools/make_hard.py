"""A corpus where each answer sits in exactly one note, so recall measures retrieval.

Every other corpus in this repository is a tie: the demo reuses 12 filler sentences across 61
notes, and the wide generator reuses two-word subject names, so a question's words match more
notes than fit in the top five and no ranking can pick the gold one. `docs/ceiling.md` measures
that. It leaves one question open: can this tool tell a good retriever from a bad one at all?
On those corpora it cannot, because everything a ranking can decide already passes.

This generator builds the corpus that answers it. The model, stated rather than fitted:

  - 40 projects, each with a two-word name that appears in no other project's notes;
  - one long note per project, about 900 words, the shape of a real project log: ten paragraphs
    on different concerns, one of which states the project's value for one field
    ("The retention window for the amber anchor project is 42 days.");
  - between one and six short notes per project, the shape of a standup note: they name the
    project and the field, and never state a value;
  - one question per project, "What is the retention window for the amber anchor project?",
    whose answer appears in the long note and nowhere else.

That is a corpus with no tie in it: one note carries the answer, and the question cannot be
answered by counting words. What makes it hard is dilution. The long note says the field once
in nine hundred words, and each short note says it once in sixty, so a bag of words over whole
documents prefers the short notes. A retriever that looks inside the note, or that scores the
paragraph rather than the document, finds the answer. Whether that is enough is a measurement,
not an assertion: `python -m tools.chunk_ablation --folder <out>` prints it.

The number of short notes per project is drawn from 1 to 6 by the fixed seed, so the corpus
carries a spread of difficulty rather than one setting, and the recall it produces is a
mixture rather than a value someone picked.

    python -m tools.make_hard --out /tmp/hard
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from trueline_gate.ingest import doc_id

ADJECTIVES = ["amber", "basalt", "cinder", "dovetail", "ember", "flint", "garnet", "hollow",
              "iron", "juniper", "kelp", "lantern", "marrow", "nettle", "onyx", "pewter",
              "quartz", "rowan", "sable", "tinder", "umber", "vellum", "willow", "yarrow"]
NOUNS = ["anchor", "beacon", "cairn", "delta", "estuary", "ferry", "gantry", "harbour",
         "inlet", "jetty", "kestrel", "ledger", "mast", "navigator", "orchard", "pier",
         "quarry", "rudder", "sextant", "trawler", "upland", "valley", "wharf", "yardarm"]

# One word each, because a question generator names a field by the noun in front of its number:
# "the retention is 121 days" gives "retention", while "the retention window for X is 121" gives
# "project", which is what the note is about rather than the field it states.
FIELDS = [("retention", "days"), ("timeout", "seconds"), ("batch", "records"),
          ("threshold", "percent"), ("queue", "messages"), ("interval", "minutes"),
          ("shards", "shards"), ("page", "rows"), ("retry", "attempts"),
          ("cache", "megabytes")]

# Ten concerns, each long enough to be a real paragraph. The point of the length is the point of
# the corpus: a note has to be long enough that one sentence inside it is hard to find.
PARAGRAPHS = [
    "Deploys went out twice this week and both were unremarkable, which after last month is the "
    "result we wanted. The rollback path was exercised on the staging copy and took four minutes "
    "end to end, slower than the number we quote but faster than the incident review assumed. "
    "Nobody had to be woken up for either one. The pipeline still runs the old image for the "
    "sidecar because the new one has not been signed off, and that is the one piece of the "
    "release I would not call finished.",
    "On-call was quiet apart from a page on the replica lag that turned out to be a reporting "
    "job holding a transaction open longer than it should. The fix is a smaller batch in that "
    "job, which is a one-line change, and it is waiting behind the release freeze. The pager "
    "policy still sends everything to the primary and nothing to the secondary, which means the "
    "person on call sees the alert twice and the person who wrote the job sees nothing.",
    "The budget conversation was shorter than last quarter. We are running under forecast on "
    "compute and over on storage, which is the pattern for the third quarter running, and the "
    "only reason it is not a problem yet is that storage is cheap where we put it. The finance "
    "partner asked for a forecast by service rather than by account, which we do not currently "
    "produce, so that is a week of work for someone who understands the tagging.",
    "Hiring is stalled at the same place it was three weeks ago: two offers out, one accepted "
    "verbally and not signed, one candidate deciding. The interview loop is still four rounds "
    "with a system design in the middle, and the feedback is that it is a good loop run by "
    "people who are tired. Nobody has proposed shortening it, because the last time we did that "
    "the bar slipped and we spent a quarter cleaning up after one hire.",
    "The incident review produced three actions and one of them is real: the dashboard that "
    "would have shown the problem an hour earlier exists and nobody looks at it, because it is "
    "on a different page from the one everyone opens. The other two are documentation, which is "
    "what actions are when nobody wants to say the fix is a project. We agreed to put the "
    "dashboard link at the top of the runbook rather than build a new view.",
    "Roadmap for the next six weeks is mostly the migration and a thin slice of the search "
    "work. The migration has been two weeks away for a month, and the honest reason is that "
    "every time we get close, something in the write path turns out to depend on the thing we "
    "are removing. The search slice is small enough that it will either ship in the first week "
    "or be cut, which is the only kind of estimate that has been reliable here.",
    "Tooling: the local dev environment still takes twenty minutes to come up on a clean "
    "machine, and half of that is a dependency we do not need in development. Two people have "
    "a script that skips it and neither script is in the repository, which is how a twenty "
    "minute setup becomes a two hour setup for the next person. The proposal is to make the "
    "skip a flag rather than a script, and it has been the proposal for two months.",
    "Documentation is better than it was: the runbooks have owners and dates now, and the "
    "oldest one is four months old rather than two years. The gap is the middle layer, the "
    "pages that explain why a system is shaped the way it is, which nobody writes because the "
    "people who know are the people who are busy. We are trying a short recorded walkthrough "
    "instead, which is worse to search and better to produce.",
    "Security review came back with two findings, both about the same credential handling, and "
    "both fixed in the same change. The review took three weeks to schedule and two days to "
    "complete, which is the ratio everyone complains about and nobody changes. The scanner "
    "still flags the old dependency in the test fixtures, where it cannot do anything, so the "
    "report has a permanent entry that everyone has learned to ignore.",
    "Vendors: the contract for the managed queue renews in the spring and the usage is well "
    "under what we pay for. The alternative is running it ourselves, which is a week of work "
    "and an on-call rotation we do not have. The decision is to renew at a smaller tier and "
    "revisit in a year, which is the decision every year, and one of these years the usage will "
    "have grown into the tier we are paying for and the decision will make itself.",
]

STANDUP = ("Standup note. We spent most of it on the {field} for the {name} project and left it "
           "open, because the number depends on the migration landing first. No value agreed "
           "today. Two people think the {field} should come down and one thinks it should stay "
           "where it is. Action: bring the {field} back once the migration is done, and do not "
           "guess at it in the meantime.")

REVIEW = ("Review note for the {name} project. The {field} came up again and we did not settle "
          "it. The argument for changing it is that the current setting was chosen before the "
          "traffic doubled, and the argument against is that the last change to it caused the "
          "outage in the spring. Nobody wants to be the person who moves the {field} without a "
          "number behind it, so it stays where it is for now.")


def _paragraph(name: str, rng: random.Random) -> str:
    return rng.choice(PARAGRAPHS).replace("we", "we", 1)


def build(out: Path, projects: int = 40, seed: int = 11) -> dict:
    rng = random.Random(seed)
    notes = out / "notes"
    notes.mkdir(parents=True, exist_ok=True)
    names = [f"{a} {n}" for a in ADJECTIVES for n in NOUNS]
    rng.shuffle(names)
    questions = []
    for i in range(projects):
        name = names[i]
        field, unit = FIELDS[i % len(FIELDS)]
        value = 10 + (i * 37) % 480
        gold_path = f"log-{i:03d} - {name}.md"
        gold_id = doc_id(Path(gold_path))
        paragraphs = [p for p in PARAGRAPHS]
        rng.shuffle(paragraphs)
        fact = (f"The {field} is {value} {unit} for the {name} project. We settled it after the "
                f"{name} review, and the number above is the one that is in force.")
        body = paragraphs[:9]
        body.insert(rng.randrange(len(body) + 1), fact)
        (notes / gold_path).write_text(
            f"---\nproject: {name}\nkind: log\n---\n\n" + "\n\n".join(body) + "\n")
        questions.append({
            "id": f"q-fact-{i + 1:03d}",
            "family": "lexical",
            "question": f"What is the {field} for the {name} project?",
            "answer": f"{value} {unit}",
            "sources": [gold_id],
        })
        # one to six short notes that name the project and the field and state no value
        for d in range(1 + (i * 7 + 3) % 6):
            text = (STANDUP if d % 2 == 0 else REVIEW).format(field=field, name=name)
            (notes / f"note-{i:03d}-{d} - {name} {field}.md").write_text(
                f"---\nproject: {name}\nkind: note\n---\n\n{text}\n")
    (out / "questions.jsonl").write_text(
        "\n".join(json.dumps(q, ensure_ascii=False) for q in questions) + "\n", encoding="utf-8")
    (out / "model.json").write_text(json.dumps(
        {"projects": projects, "seed": seed, "notes": len(list(notes.glob("*.md"))),
         "distractors_per_project": "1 + (i * 7 + 3) % 6, so one to six"}, indent=2))
    return {"notes": len(list(notes.glob("*.md"))), "questions": len(questions)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="/tmp/trueline-hard")
    ap.add_argument("--projects", type=int, default=40)
    ap.add_argument("--seed", type=int, default=11)
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists():
        import shutil
        shutil.rmtree(out)
    made = build(out, a.projects, a.seed)
    print(f"hard corpus: {made['notes']} notes, {made['questions']} questions in {out}")


if __name__ == "__main__":
    main()
