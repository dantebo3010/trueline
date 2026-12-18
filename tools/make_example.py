from pathlib import Path

NOTES = {
"2025-11-04 - deploy checklist.md": """---
date: 2025-11-04
tags: [deploy, runbook]
---

# Deploy checklist

The deploy window is Tuesday 10:00 to 12:00 IST. Anything outside it needs Ravi's approval.

Steps: freeze merges, tag the release, run the migration with `--dry-run` first, then the
worker before the API. The health endpoint is `GET /healthz` and it must answer 200 for two
consecutive minutes before the load balancer is switched.

Rollback is the previous tag plus the down migration. The database snapshot from 06:00 is
the floor: we cannot roll back past it.
""",
"2025-11-11 - incident postmortem.md": """---
date: 2025-11-11
tags: [incident]
---

# Postmortem: the 40 minute ingestion gap

Between 14:12 and 14:52 no documents were ingested. Cause: the queue consumer hit its
retry budget of four attempts during a broker failover and then stopped rather than backing
off. The alert fired at 800 queued messages, which was fifteen minutes too late.

Actions: retry budget raised to six with exponential backoff, alert threshold moved to 400,
and a dead-letter queue added. Owner: Priya. Due 2025-11-25.
""",
"2025-11-18 - pricing decision.md": """---
date: 2025-11-18
tags: [pricing]
---

# Pricing for the team plan

The team plan is 2,400 rupees per month for up to ten seats, then 220 rupees per seat.
Annual prepay gets two months free, which is the same discount we gave the first ten
customers by hand.

We are not doing usage-based pricing this year. The reason is billing complexity, not
demand: three of the five design partners said they would pay per document but none of them
could say what a document is.
""",
"2025-11-25 - retry policy.md": """---
date: 2025-11-25
tags: [reliability]
---

# Retry policy, final

Six attempts, exponential backoff starting at 250 ms with a ceiling of eight seconds. After
six attempts the message goes to the dead-letter queue, and the on-call person gets a page.

The old policy was four attempts with no ceiling, which is what turned the broker failover
into a forty minute gap.
""",
"2025-12-02 - hiring plan.md": """---
date: 2025-12-02
tags: [hiring]
---

# Hiring plan for Q1

Two backend engineers, one of them focused on ingestion. One designer, part time. No
manager hire until we are nine people, which is Meera's call.

Budget is 42 lakh for the quarter including recruiting fees. Interviews are two technical
rounds plus a paid half-day exercise, and we pay 15,000 rupees for the exercise.
""",
"2025-12-09 - dashboard notes.md": """---
date: 2025-12-09
tags: [dashboards]
---

# What the dashboard should show

Four numbers on the first screen: documents ingested today, the ingestion lag p95, failed
ingestions, and search latency p95. Everything else is a click away.

The lag number is the one people ask about. It is measured from document creation time to
the document being searchable, not to the database write, because the second number flatters
us.
""",
"2025-12-16 - vendor review.md": """---
date: 2025-12-16
tags: [vendors]
---

# Vector database vendor review

We compared three: the managed one we already use, the open source one, and the one the
sales team keeps emailing about. The managed one wins on operations and loses on cost at
roughly ten million vectors, which we will hit in about fourteen months at current growth.

Decision: stay, revisit in September when the annual contract renews. Arun owns the
revisit. Nothing changes before then.
""",
"2026-01-06 - onboarding notes.md": """---
date: 2026-01-06
tags: [onboarding]
---

# Onboarding, first week

Day one: laptop, accounts, and read the postmortems. Day two: run the test suite and break
something in staging on purpose. Day three to five: ship a small fix with a reviewer.

The thing that surprises people is how much of the system is one service with two workers.
The architecture diagram is out of date and Priya knows it.
""",
"2026-01-13 - search quality.md": """---
date: 2026-01-13
tags: [search]
---

# Search quality, where we are

Recall at five on our own question set is 0.86. The misses are mostly recent notes: a note
written this week is competing against four years of older notes with similar words.

We are not adding a reranker yet. First we want a baseline we can gate in CI, so a change
to chunking or indexing cannot quietly make it worse. That is the current project.
""",
"2026-01-20 - budget.md": """---
date: 2026-01-20
tags: [budget]
---

# Engineering budget, first half

Infrastructure is 1.9 lakh per month, of which 1.1 is the managed vector database. Tools
are 40 thousand per month. The rest is contingency.

If we move the vector store in September, the infrastructure line drops to about 1.2 lakh,
which pays for the two Q1 hires' tooling without a new approval.
""",
"2026-01-27 - support rota.md": """---
date: 2026-01-27
tags: [support]
---

# Support rota

One engineer per week, Monday to Monday. The rota is in the team calendar and the handover
is a fifteen minute call, not a document.

Anything that takes more than two hours goes to the person who owns the area rather than
staying with the rota. The rota is for triage, not for absorbing a project.
""",
"2026-02-03 - release notes.md": """---
date: 2026-02-03
tags: [release]
---

# Release notes, February

Search now returns the note's date next to the title, which people asked for more than any
other change last quarter. Ingestion retries six times instead of four. The dashboard shows
lag measured to searchable, not to written.

Known issue: a note edited twice in the same minute can appear twice in results until the
next reindex. Fix is scheduled for the end of the month.
""",
}


def build() -> None:
    root = Path(__file__).resolve().parent.parent / "examples" / "team-notes"
    root.mkdir(parents=True, exist_ok=True)
    for name, body in NOTES.items():
        (root / name).write_text(body)
    print(f"{len(NOTES)} notes in {root}")


if __name__ == "__main__":
    build()
