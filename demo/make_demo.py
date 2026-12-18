"""Build the two demo corpora the README's first screen shows.

corpus-v1 is a clean engineering journal: 61 dated notes, a few subjects whose
numbers change over time, a handful of ticket references, no duplicates.

corpus-v2 is the same journal six weeks later, after a bad import: 50 documents
arrived, 15 of them restatements of notes that already existed, 30 of them
meeting notes that repeat the same words, and one note was deleted.

Nothing here is anyone's notes. The point is that `trueline gate` catches what the
import did, names the mechanism, and exits non-zero before a user notices.

    python demo/make_demo.py
"""
from __future__ import annotations

import random
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# subject -> [(date, the sentence carrying the value), ...]
THREADS = {
    "ingest-timeout": [("2024-03-04", "The ingest timeout is 30 seconds, and anything slower is dropped."),
                       ("2025-01-22", "The ingest timeout is 45 seconds now; the 30 second limit dropped real files."),
                       ("2026-09-14", "The ingest timeout is 60 seconds. Large CSVs need the headroom.")],
    "queue-alert": [("2024-05-11", "The queue alert fires at 500 messages, which is too early."),
                    ("2025-06-02", "The queue alert fires at 800 messages after two weeks of tuning."),
                    ("2026-10-01", "The queue alert fires at 1200 messages; 800 was paging on normal load.")],
    "batch-size": [("2024-04-18", "The batch size is 200 records, which keeps memory under 2 gb."),
                   ("2025-03-09", "The batch size is 500 records; 200 made the backfill take all night."),
                   ("2026-11-20", "The batch size is 250 records again, because 500 broke the writer.")],
    "log-retention": [("2024-02-27", "Log retention is 30 days, and legal wants 90."),
                      ("2025-04-14", "Log retention is 14 days. Nobody read the 30 day window."),
                      ("2026-08-08", "Log retention is 45 days for the payment service only.")],
    "pool-size": [("2024-06-30", "The connection pool is 20 connections, and it is always saturated."),
                  ("2025-09-19", "The connection pool is 40 connections; the saturation went away."),
                  ("2026-07-12", "The connection pool is 32 connections after the proxy change.")],
    "shard-count": [("2024-07-21", "The index has 12 shards, chosen when the corpus was small."),
                    ("2025-11-05", "The index has 24 shards; 12 could not keep up with writes."),
                    ("2026-06-18", "The index has 16 shards. 24 was over-sharded and slow to query.")],
    "retry-limit": [("2024-09-02", "The retry limit is 3 attempts with exponential backoff."),
                    ("2025-12-11", "The retry limit is 5 attempts; 3 gave up during the outage."),
                    ("2026-05-27", "The retry limit is 4 attempts. 5 doubled the storm.")],
    "cache-ttl": [("2024-10-15", "The cache ttl is 300 seconds, which is arbitrary."),
                  ("2025-07-24", "The cache ttl is 900 seconds after measuring the hit rate."),
                  ("2026-04-03", "The cache ttl is 600 seconds; 900 served stale prices.")],
    "disk-alert": [("2024-11-08", "The disk alert fires at 80 percent, which is too late."),
                   ("2025-08-16", "The disk alert fires at 85 percent, and it is still too late."),
                   ("2026-03-21", "The disk alert fires at 70 percent after the second outage.")],
    "page-size": [("2024-12-19", "The page size is 50 rows, and the UI feels slow."),
                  ("2025-10-30", "The page size is 100 rows; 50 was a round trip per scroll."),
                  ("2026-02-14", "The page size is 75 rows after the mobile complaints.")],
}

REFERENCES = [
    ("2024-01-17", "ticket", "TICKET-4471", "The nightly backfill failed on a null date and I filed TICKET-4471."),
    ("2024-04-09", "order", "ORDER-88213", "The hardware order arrived late, ORDER-88213, and support credited the shipping."),
    ("2024-08-23", "bug", "BUG-2210", "The duplicate key bug is BUG-2210 and it is in the writer, not the reader."),
    ("2025-02-06", "ticket", "TICKET-5519", "Filed TICKET-5519 for the fan noise; the vendor replaced the unit."),
    ("2025-05-13", "invoice", "INVOICE-77120", "The cloud invoice is INVOICE-77120 and it is 12 percent over forecast."),
    ("2025-09-01", "bug", "BUG-3087", "BUG-3087 is the timezone drift in the daily rollup, fixed in the next release."),
    ("2026-01-12", "ticket", "TICKET-6304", "TICKET-6304 tracks the migration off the old queue, still open."),
    ("2026-05-06", "order", "ORDER-91455", "Reordered the SSDs, ORDER-91455, two units this time."),
    ("2026-09-29", "bug", "BUG-4412", "BUG-4412 is the cache stampede under the new load test."),
    ("2026-11-11", "invoice", "INVOICE-80533", "INVOICE-80533 has the storage line item wrong; finance is on it."),
]

FILLER = [
    "The pager went off twice and both times it was the same dashboard.",
    "I spent the morning reading the query plan instead of guessing.",
    "The fix was smaller than the diagnosis, as usual.",
    "Nothing about this is elegant, but it is observable now.",
    "The dashboard is the only reason anyone noticed at all.",
    "I wrote the numbers down because memory is a bad instrument.",
    "The alternative was a rewrite and nobody has the appetite for that.",
    "Two people asked why the latency chart looks like that; now there is an answer.",
    "The load test lied until we fixed the timer.",
    "This is the third time this month and the pattern is clear.",
    "I would rather have a boring fix than a clever one here.",
    "The alert fires late and everyone has learned to ignore it.",
]

SUBJECTS = ["the ingest worker", "the query path", "the backfill job", "the pricing service",
            "the dashboard", "the migration", "the writer", "the scheduler", "the export job",
            "the search index", "the cache layer", "the admin console"]

WEEKLY = ("Weekly sync notes. We talked about ingest, the queue, latency, the backfill, the deploy, "
          "the alert, the dashboard, and the index. Action items: look at ingest, look at the queue, "
          "look at latency, look at the backfill. Next week: ingest, queue, latency, backfill, deploy, "
          "alert, dashboard, index. Nothing was decided about ingest or the queue or latency.")


def write(path: Path, date: str, title: str, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\ndate: {date}\ntitle: {title}\n---\n\n{body.strip()}\n", encoding="utf-8")


def build_v1(root: Path, rng: random.Random) -> list[tuple[str, str, str]]:
    notes: list[tuple[str, str, str]] = []
    for slug, entries in THREADS.items():
        for date, sentence in entries:
            extra = " ".join(rng.sample(FILLER, 2))
            title = f"{slug.replace('-', ' ').capitalize()} notes"
            body = f"{sentence} {extra} The {slug.replace('-', ' ')} matters more than it looks."
            notes.append((date, title, body))
    for date, kind, ref, sentence in REFERENCES:
        extra = " ".join(rng.sample(FILLER, 2))
        notes.append((date, f"{kind.capitalize()} {ref.split('-')[1]}", f"{sentence} {extra}"))
    for i in range(21):
        subject = SUBJECTS[i % len(SUBJECTS)]
        date = f"{2024 + (i % 3)}-{(i % 12) + 1:02d}-{(i * 3 % 27) + 1:02d}"
        extra = " ".join(rng.sample(FILLER, 3))
        notes.append((date, f"Notes on {subject}", f"{extra} {subject.capitalize()} is the thing I keep coming back to."))
    for date, title, body in notes:
        write(root / f"{date} - {title}.md", date, title, body)
    return notes


def build_v2(root: Path, notes: list[tuple[str, str, str]]) -> dict:
    """v1, plus the import that broke it."""
    root.mkdir(parents=True, exist_ok=True)
    for date, title, body in notes:
        write(root / f"{date} - {title}.md", date, title, body)

    # 30 restatements: five notes imported six times each, every copy a little longer,
    # which is what a bad sync from three devices actually produces
    sources = sorted(notes, key=lambda n: n[0])[:5]
    n = 0
    for date, title, body in sources:
        for k in range(6):
            n += 1
            new_date = f"2026-12-{n:02d}"
            words = body.split()
            restated = (f"Restating this so it is not lost. {body} "
                        f"To be clear about the same point again: {' '.join(words[:14])}. "
                        f"And once more, because the sync duplicated it: {' '.join(words[:10])}. "
                        f"This repeats what the earlier note said, in more words, and adds nothing.")
            write(root / f"{new_date} - {title} (restated {k + 1}).md", new_date, title, restated)

    # 20 meeting notes that share the vocabulary and answer nothing
    for i in range(20):
        date = f"2026-11-{(i % 28) + 1:02d}"
        write(root / f"{date} - Weekly sync {i + 1}.md", date, f"Weekly sync {i + 1}", WEEKLY)

    # one note is gone: the oldest thing in the journal
    oldest = min(notes, key=lambda n: n[0])
    path = root / f"{oldest[0]} - {oldest[1]}.md"
    if path.exists():
        path.unlink()
    return {"restated": n, "weekly": 20, "copies": 0, "removed": oldest[1]}


def main() -> None:
    for name in ("corpus-v1", "corpus-v2"):
        p = ROOT / name
        if p.exists():
            shutil.rmtree(p)
    rng = random.Random(7)
    notes = build_v1(ROOT / "corpus-v1", rng)
    added = build_v2(ROOT / "corpus-v2", notes)
    print(f"corpus-v1: {len(notes)} notes")
    print(f"corpus-v2: {len(notes) + added['restated'] + added['weekly'] - 1} documents, "
          f"{added['restated']} restatements of 5 notes, {added['weekly']} meeting notes, 1 removed")


if __name__ == "__main__":
    main()
