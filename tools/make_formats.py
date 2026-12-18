"""Build the format fixtures: source code, transcripts and PDFs.

Each fixture is small, deterministic and synthetic, so the question count the gate derives
from it can be measured and quoted in the README rather than described.

    python -m tools.make_formats
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "fixtures"

CODE = {
    "py/retry.py": '''"""Retry helper."""
MAX_ATTEMPTS = 4


def backoff(attempt, base=0.25):
    """Exponential backoff with a hard ceiling of eight seconds."""
    return min(8.0, base * (2 ** attempt))


def run_with_retry(fn, attempts=MAX_ATTEMPTS):
    """Call fn until it stops raising, or give up after MAX_ATTEMPTS."""
    last = None
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as exc:  # the caller decides what is fatal
            last = exc
    raise last
''',
    "js/debounce.js": '''// Debounce a function by a fixed window.
const DEFAULT_WINDOW_MS = 250;

export function debounce(fn, windowMs = DEFAULT_WINDOW_MS) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), windowMs);
  };
}
''',
    "go/queue.go": '''package queue

// Capacity is the number of messages the queue holds before it sheds load.
const Capacity = 800

type Queue struct {
	items []string
}

func (q *Queue) Push(item string) {
	if len(q.items) >= Capacity {
		q.items = q.items[1:]
	}
	q.items = append(q.items, item)
}
''',
    "rs/ledger.rs": '''/// The ledger keeps at most this many entries in memory.
pub const MAX_ENTRIES: usize = 10_000;

pub struct Ledger {
    entries: Vec<String>,
}

impl Ledger {
    pub fn record(&mut self, entry: String) {
        if self.entries.len() == MAX_ENTRIES {
            self.entries.remove(0);
        }
        self.entries.push(entry);
    }
}
''',
    "sql/report.sql": '''-- Monthly active users, counted by distinct account id.
SELECT date_trunc('month', seen_at) AS month,
       count(DISTINCT account_id) AS active_accounts
FROM events
WHERE event_name = 'session_start'
GROUP BY 1
ORDER BY 1 DESC;
''',
    "sh/deploy.sh": '''#!/usr/bin/env bash
# Deploy the worker, then wait for the health endpoint to answer.
set -euo pipefail
REGION="${REGION:-ap-south-1}"
deploy() { ./bin/worker deploy --region "$REGION"; }
wait_for_health() { until curl -fsS localhost:8080/health; do sleep 2; done; }
deploy
wait_for_health
''',
}

TRANSCRIPTS = {
    "2026-03-04 - standup.vtt": '''WEBVTT

1
00:00:01.000 --> 00:00:06.000
Priya: The ingest timeout is 45 seconds now, up from 30, and nothing has timed out since.

2
00:00:06.500 --> 00:00:11.000
Arun: The queue alert still fires at 800 messages, which is too early on Mondays.

3
00:00:11.500 --> 00:00:16.000
Priya: Agreed, we can move it to 1200 once the dashboard catches up.
''',
    "2026-03-11 - review.vtt": '''WEBVTT

1
00:00:02.000 --> 00:00:08.000
Arun: The queue alert is 1200 messages as of this morning, and the paging stopped.

2
00:00:08.500 --> 00:00:13.000
Meera: The retry budget is four attempts, and we agreed to keep it there.

3
00:00:13.500 --> 00:00:19.000
Priya: Batch size goes to 500 next sprint, not this one.
''',
    "2026-03-18 - retro.vtt": '''WEBVTT

1
00:00:01.000 --> 00:00:07.000
Meera: The retry budget of four attempts covered every failure this week.

2
00:00:07.500 --> 00:00:12.000
Arun: The batch size is 500 now and the import takes eleven minutes.

3
00:00:12.500 --> 00:00:17.000
Priya: The ingest timeout stays at 45 seconds.
''',
}

PDF_PAGES = {
    "runbook": ("Runbook: ingestion", [
        "The ingest timeout is 45 seconds. Anything slower is dropped and retried later.",
        "The queue alert fires at 1200 messages. Below that, the dashboard is the only signal.",
        "The retry budget is four attempts with exponential backoff, ceiling eight seconds.",
    ]),
    "policy": ("Policy: retention", [
        "Log retention is 30 days for application logs and 90 days for audit logs.",
        "The batch size for exports is 500 records per request.",
        "Deletion requests are processed within seven days.",
    ]),
}


def build(force_pdfs: bool = False) -> None:
    for folder, files in (("code", CODE), ("transcripts", TRANSCRIPTS)):
        target = FIX / folder
        if target.exists():
            shutil.rmtree(target)
        for rel, body in files.items():
            path = target / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)

    pdf_dir = FIX / "pdf"
    # Chrome prints the PDFs. Without it the existing ones stay: deleting fixtures because a
    # tool is missing turns a skipped step into a broken tree.
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    existing = sorted(pdf_dir.glob("*.pdf")) if pdf_dir.exists() else []
    if existing and not force_pdfs:
        # Chrome's PDF writer stamps a different /ID and Creator on every run, so a
        # regenerate would dirty the tree without changing a word. The committed files are
        # the fixture; --force rebuilds them deliberately.
        print(f"note: {len(existing)} PDFs already committed, left as they are (--force rebuilds)")
        chrome = None
    elif not chrome:
        print("note: no chrome on this machine, so fixtures/pdf is left as it is")
    else:
        if pdf_dir.exists():
            shutil.rmtree(pdf_dir)
        pdf_dir.mkdir(parents=True)
    for name, (title, paragraphs) in (PDF_PAGES.items() if chrome else ()):
        html = "<h1>%s</h1>" % title + "".join("<p>%s</p>" % p for p in paragraphs)
        tmp = pdf_dir / f"{name}.html"
        tmp.write_text(html)
        out = pdf_dir / f"{name}.pdf"
        subprocess.run([chrome, "--headless", "--disable-gpu", "--no-sandbox",
                        "--no-pdf-header-footer", "--deterministic-mode",
                        f"--print-to-pdf={out}", tmp.as_uri()],
                       capture_output=True)
        tmp.unlink(missing_ok=True)
    # chrome stamps its own creation date into the PDF; strip it so a regenerate is a no-op
    for pdf in (pdf_dir.glob("*.pdf") if pdf_dir.exists() else []):
        raw = pdf.read_bytes()
        raw = re.sub(rb"/(?:CreationDate|ModDate)\s*\([^)]*\)", b"", raw)
        raw = re.sub(rb"/ID\s*\[[^]]*\]", b"", raw)
        pdf.write_bytes(raw)
    print("fixtures written:", sum(1 for _ in FIX.rglob("*") if _.is_file()), "files under fixtures/")


if __name__ == "__main__":
    import sys
    build(force_pdfs="--force" in sys.argv)
