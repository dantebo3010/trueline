"""Vault-S: a synthetic personal vault with known ground truth.

The point is reproducibility without disclosure. A stranger clones the repo, runs
this, and gets a corpus whose answers are known, so every number in the results
table can be rebuilt without anyone's real notes.

What it contains, by construction:
  - three years of dated notes from a fictional person
  - belief threads that change: the same question answered differently at
    different dates, with the newest answer recorded as ground truth
  - near-duplicate notes (a copy that drifted), so duplicate noise is present
  - exact identifiers (order and ticket numbers) that embeddings blur and grep
    catches
  - facts that appear exactly once, and questions whose answers appear nowhere
  - multi-hop pairs: a person named in one note, a decision in another

    python -m tools.make_vault_s --notes 300 --out tests/vault-s

Writes the vault plus ground-truth.json (questions, sources, stale ids).
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import date, timedelta
from pathlib import Path

TOPICS = {
    "running": ("training", ["I want to run a half marathon this year.",
                              "Three runs a week is the plan. Long one on Sunday.",
                              "I am dropping to two runs a week, the knee is complaining.",
                              "Two runs a week is the honest number. Half marathon is off."]),
    "moving": ("career", ["I will not move cities for a job. Staying near family wins.",
                           "I would move for the right role. I keep changing my mind about this.",
                           "Moving is back on the table if the offer is remote-first.",
                           "Remote-first is the only version of moving I would accept."]),
    "budget": ("money", ["Budget: 40k a month, no exceptions.",
                          "The 40k budget lasted eleven days. Raising it to 55k.",
                          "55k is working. The fix was cooking, not the number."]),
    "sideproject": ("projects", ["The side project should be a small tool, not a platform.",
                                  "I keep adding features. It is becoming a platform. Stop.",
                                  "Cut it back to one screen. One job."]),
    "laptop": ("tools", ["Bought a laptop on 14 March, order 88213, 78k, three year warranty.",
                          "The laptop fan is loud under load. Support ticket 55190 opened.",
                          "Support replaced the fan. Ticket 55190 closed."]),
    "reading": ("reading", ["I want to read thirty books this year.",
                             "Twenty is the honest number, and I am behind on it.",
                             "Ten books read properly beats thirty skimmed."]),
    "phone": ("tools", ["The phone is the first thing I pick up and the last thing I put down.",
                         "Phone stays in the other room after nine.",
                         "The nine o'clock rule lasted a week and then the phone won."]),
    "jobsearch": ("career", ["I will apply to ten roles a month until something lands.",
                              "Applying cold is not working, referrals are the only route.",
                              "Both, and the referral first, every time."]),
    "family": ("family", ["I am not going back to repair things with my parents this year.",
                           "One call a month is the compromise I can live with.",
                           "One call a month is working, and I will not promise more."]),
    "friendship": ("people", ["I keep my circle small on purpose.",
                               "Small circle, but I should be the one who calls first.",
                               "I called first three times this month and it changed the friendship."]),
    "savings": ("money", ["Emergency fund first, everything else after.",
                           "The emergency fund is three months, which is not enough.",
                           "Six months is the target and I am halfway."]),
    "travel": ("travel", ["One big trip a year, no exceptions.",
                           "Two short trips beat one big one, I keep learning this.",
                           "Short trips win. The big trip is a story, the short ones are rest."]),
    "writing": ("projects", ["I should write in public every week.",
                              "Weekly is too much. Monthly, and only when there is something to say.",
                              "Monthly, and the rule is one honest paragraph, not a post."]),
    "sleep": ("health", ["Sleep is the thing I keep trading away for work.",
                          "Lights out by 11.30, phone charging outside the room.",
                          "The 11.30 rule survived two weeks, then died."]),
}

PEOPLE = ["Ravi", "Meera", "Anand", "Sana", "Joseph", "Divya", "Karthik", "Nithya", "Farhan", "Priya", "Vikram", "Lakshmi"]
PLACES = ["Pune", "Hyderabad", "Chennai", "Kochi"]
SENTENCES = [
    "Spent the morning on admin and the afternoon on the thing that actually mattered.",
    "The list got shorter by two items and longer by three, which is the usual trade.",
    "Walked to the market, bought nothing, came back with a better plan for the week.",
    "Read for an hour before bed instead of scrolling, and slept better for it.",
    "The meeting ran long and could have been a paragraph.",
    "Cleared the desk properly for the first time in a month.",
    "Cooked instead of ordering, which is the whole budget fix in one sentence.",
    "The commute is where most of the thinking happens now.",
    "Wrote the ugly first draft and left it alone, which is progress.",
    "Paid the bills early so the rest of the month has room in it.",
    "Called home. Short call, good call.",
    "Fixed the small annoying thing instead of working around it again.",
    "The plan for next week is three items, not ten.",
    "Took the long way back to think about the offer.",
    "Said no to one thing and it felt like a promotion.",
    "The notebook is filling up faster than the inbox, which is the right ratio.",
    "Started the day with the hard thing and the rest was easy.",
    "The numbers in the spreadsheet finally agree with each other.",
    "Deleted an app that was costing an hour a day.",
    "Booked the ticket before talking myself out of it.",
    "Rearranged the room and somehow the week rearranged too.",
    "Two hours of quiet work beat six hours of interrupted work.",
    "The old laptop still works, which postpones a decision I did not want to make.",
    "Kept the promise to myself about the early night.",
]


def filler(rng: random.Random, n: int = 2) -> str:
    """Coherent padding, not word salad.

    Real notes are prose. Random words would make the corpus unrealistic in a way
    that punishes cross-encoders for the wrong reason, so the padding here is
    whole sentences plus one number that keeps each note distinct.
    """
    picked = rng.sample(SENTENCES, n)
    return " ".join(picked) + f" Item {rng.randint(100, 999)}."


def d(y: int, m: int, day: int) -> date:
    return date(y, m, day)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--notes", type=int, default=300)
    ap.add_argument("--out", default="tests/vault-s")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--shape", default="A", choices=["A", "B"],
                    help="B: fewer belief threads, more identifiers, shorter notes")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    out = Path(a.out)
    if out.exists():
        import shutil
        shutil.rmtree(out)

    shape_b = a.shape == "B"
    docs: list[dict] = []

    def add(path: str, when: date, text: str, source: str) -> None:
        docs.append({"path": path, "date": when.isoformat(), "text": text.strip(), "source": source})

    # 1. Belief threads: the temporal core.
    threads = {}
    start = d(2024, 2, 1)
    topic_items = list(TOPICS.items())
    if shape_b:
        topic_items = topic_items[:5]          # fewer threads to contradict
    for name, (topic, stances) in topic_items:
        threads[name] = []
        for i, stance in enumerate(stances):
            when = start + timedelta(days=90 * i + rng.randint(0, 20))
            path = f"{when.isoformat()} - {name} note {i+1}.md"
            body = f"{stance}\n\n{filler(rng)}"
            add(path, when, body, "journal")
            threads[name].append({"path": path, "date": when.isoformat(), "text": stance,
                                  "body": body})

    # 2. Filler notes, dated across the range, so the corpus has realistic noise.
    while len(docs) < a.notes - 30:
        when = start + timedelta(days=rng.randint(0, 1000))
        person = rng.choice(PEOPLE)
        place = rng.choice(PLACES)
        kind = rng.random()
        if shape_b and kind < 0.6:
            text = (f"Order {rng.randint(10000, 99999)} delivered. Ticket {rng.randint(1000, 9999)} "
                    f"opened and closed the same day.")
            path = f"Keep/{when.isoformat()} {rng.randint(1000,2359)}.md"
            src = "keep"
        elif kind < 0.45:
            text = (f"Met {person} about {rng.choice(list(TOPICS))}. Talked about {place} "
                    f"and the plan for next month. {filler(rng)}")
            path = f"Keep/{when.isoformat()} {rng.randint(1000,2359)}.md"
            src = "keep"
        elif kind < 0.8:
            text = (f"{rng.choice(['Ran', 'Skipped the run', 'Walked'])} in the morning. "
                    f"{rng.choice(['Good day.', 'Tired.', 'Long one.'])} "
                    f"Logged {rng.randint(2, 12)} km and {rng.randint(1, 4)} calls. {filler(rng)}")
            path = f"Daily/{when.isoformat()}.md"
            src = "daily"
        else:
            quote = rng.choice(['Do the boring part first.', 'Slow is smooth, smooth is fast.',
                                'Write it down or it did not happen.', 'Constraints are a gift.',
                                'The plan is a hypothesis.', 'Taste is a muscle.'])
            text = f"Quote worth keeping: {quote} - {rng.choice(PEOPLE)}, {when.isoformat()}. {filler(rng, 8)}"
            path = f"Quotes/quote {when.isoformat()}.md"
            src = "quote"
        add(path, when, text, src)

    # 3. Near-duplicates: a copy that drifted by one line.
    for name in ["budget", "running", "sideproject"]:
        src = threads[name][-1]
        add(src["path"].replace(".md", " copy.md"), date.fromisoformat(src["date"]),
            src["body"] + "\n\nOne line changed after rereading it.", "keep")

    # 4. A multi-hop pair: the person, then the decision, in different notes.
    add("2025-06-10 - Ravi and the flat.md", d(2025, 6, 10),
        "Ravi is my flatmate. We agreed the deposit splits 60/40 because he takes the bigger room.", "journal")
    add("2025-07-02 - Deposit settled.md", d(2025, 7, 2),
        "Deposit paid. Ravi's share came through on time, the 60/40 held.", "journal")

    # 5. Conversation log: what an assistant would have seen, for level 2.
    chat_topics = ["the budget", "the offer", "the flat", "the laptop", "training", "sleep"]
    for i in range(60):
        when = start + timedelta(days=rng.randint(0, 1000))
        topic = rng.choice(chat_topics)
        lines = [f"me: quick one about {topic}, what do you think",
                 f"assistant: depends what you want out of it. what is the constraint?",
                 f"me: {rng.choice(['time', 'money', 'energy', 'the lease'])} mostly",
                 f"assistant: then {rng.choice(['do the smaller version first', 'write it down and revisit in a week', 'set the number and stop arguing with it'])}",
                 f"me: ok. {rng.choice(['that helps', 'fair', 'i will try that'])}"]
        add(f"conversations/{when.isoformat()} chat {i:02d}.md", when, "\n".join(lines), "conversation")

    # 6. Work record: PR-shaped notes, for level 3.
    for i in range(40):
        when = start + timedelta(days=rng.randint(0, 1000))
        text = (f"PR {1000+i}: {rng.choice(['fix retry backoff', 'add index on events', 'split the loader', 'drop the unused flag'])}. "
                f"Reviewer asked for {rng.choice(['a test', 'a smaller diff', 'a note in the changelog'])}. "
                f"Merged after {rng.randint(1, 6)} rounds.")
        if not shape_b:
            add(f"work/pr-{1000+i}.md", when, text, "work")

    for doc in docs:
        p = out / doc["path"]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"---\ndate: {doc['date']}\n---\n\n{doc['text']}\n", encoding="utf-8")

    # Ground truth, built from the structure rather than from reading the corpus.
    import hashlib
    def did(path: str) -> str:
        return "d" + hashlib.sha1(path.encode()).hexdigest()[:10]

    qs, n = [], 0
    def q(family: str, question: str, sources: list[str], stale: list[str] | None = None,
          answerable: bool = True, answer: str = "") -> None:
        nonlocal n
        n += 1
        qs.append({"id": f"s{n:03d}", "family": family, "question": question,
                   "sources": sources, "stale": stale or [], "answerable": answerable,
                   "answer_notes": answer, "as_of": "2026-12-17"})

    for name, (topic, stances) in topic_items:
        t = threads[name]
        q("current_belief", f"what do I think about {name} now", [did(t[-1]["path"])],
          stale=[did(x["path"]) for x in t[:-1]], answer=stances[-1])
        if len(t) >= 2:
            q("superseded", f"did I stick with my first plan on {name}",
              [did(t[-1]["path"])], stale=[did(t[0]["path"])],
              answer=f"changed: {stances[0]} -> {stances[-1]}")
    for i, (name, (topic, stances)) in enumerate(topic_items):
        t = threads[name][0]
        q("pinpoint", f"what did I write about {name} first", [did(t["path"])], answer=stances[0])
    lap = threads["laptop"]
    q("pinpoint", "which order number was the laptop", [did(lap[0]["path"])], answer="88213")
    q("pinpoint", "what ticket number did support give me", [did(lap[1]["path"])], answer="55190")
    q("multi_hop", "who is Ravi and how did we split the deposit",
      [did("2025-06-10 - Ravi and the flat.md"), did("2025-07-02 - Deposit settled.md")],
      answer="flatmate, 60/40")
    daily = [d0 for d0 in docs if d0["source"] == "daily"][:6]
    q("aggregation", "how many days did I skip the run", [did(x["path"]) for x in daily],
      answer="count from the daily notes")
    q("unanswerable", "what did the doctor say about my back", [], answerable=False,
      answer="not in the notes")
    q("unanswerable", "what is my passport number", [], answerable=False, answer="not in the notes")

    paths = {d0["path"] for d0 in docs}
    ids = {did(p) for p in paths}
    for qq in qs:
        for sid in qq["sources"]:
            if sid not in ids:
                raise SystemExit(f"ground-truth source {sid} does not exist: {qq['id']}")
        if qq["answerable"] and not qq["sources"]:
            raise SystemExit(f"answerable question with no sources: {qq['id']}")

    gt = out.parent / "vault-s-ground-truth.json"
    gt.write_text(json.dumps({"notes": len(docs), "questions": qs}, indent=2), encoding="utf-8")

    # Same shape as evals/questions.yaml, so `make eval` runs on Vault-S unchanged.
    lines = ["# Generated from Vault-S. Do not edit; regenerate instead.", "questions:"]
    for qq in qs:
        lines += [f"  - id: {qq['id']}", f"    family: {qq['family']}",
                  f"    question: {qq['question']}",
                  f"    sources: [{', '.join(qq['sources'])}]",
                  f"    answerable: {'true' if qq['answerable'] else 'false'}",
                  f"    answer_notes: {qq['answer_notes']}", f"    as_of: {qq['as_of']}"]
    (out.parent / "vault-s-questions.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"vault-s: {len(docs)} notes, {len(qs)} questions -> {out}")
    print(f"ground truth: {out.parent / 'vault-s-ground-truth.json'}")


if __name__ == "__main__":
    main()
