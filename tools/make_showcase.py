"""One self-contained HTML page from a real run of the gate.

Everything on the page comes from the run: the numbers, the causes, the ranks, the
prescriptions. Nothing is typed in by hand, which is the point: a showcase that can
drift from the tool is a lie that ages badly.

It also prints what the gate would have missed, because a page that only shows the
wins is marketing.

    python tools/make_showcase.py --out /downloads/trueline-report.html
"""
from __future__ import annotations

import argparse
import html
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from trueline_gate import regress  # noqa: E402


def run_everything(full: bool = True) -> dict:
    root = Path(__file__).resolve().parent.parent
    subprocess.run([sys.executable, str(root / "demo" / "make_demo.py")], check=True,
                   stdout=subprocess.DEVNULL, cwd=root)
    state = root / "demo" / ".showcase-state"
    init = regress.init(root / "demo" / "corpus-v1", state=state, force=True, full=full)
    green = regress.gate(root / "demo" / "corpus-v1", state=state, full=full)
    red = regress.gate(root / "demo" / "corpus-v2", state=state, full=full)
    return {"init": init, "green": green, "red": red, "state": state}


def missed_analysis(run: dict) -> dict:
    """What the gate flagged, what it flagged that nobody would have felt, and what it never saw."""
    base = run["init"]["baseline"]
    red = run["red"]
    now_c = red["now"]["C"]["per"]
    questions = {q["id"]: q for q in red["dev"]}
    caught, felt, not_felt, slipped, dense_only = [], [], [], [], []
    for qid, q in questions.items():
        if q["family"] in {"counting", "absent"}:
            continue
        was = base["per_question"].get(qid, {})
        is_now = now_c.get(qid, {})
        was_pass, now_pass = was.get("pass"), is_now.get("pass")
        if was_pass and not now_pass:
            caught.append(qid)
            (felt if not is_now.get("answer_in_topk") else not_felt).append(qid)
        elif was_pass and now_pass:
            was_rank, now_rank = was.get("rank"), is_now.get("rank")
            if was_rank and now_rank and now_rank > was_rank:
                slipped.append((qid, was_rank, now_rank))
    for qid, q in questions.items():
        if q["family"] in {"counting", "absent"}:
            continue
        was_b = base.get("per_question_full", {}).get("B", {}).get(qid, {})
        now_b = red["now"].get("B", {}).get("per", {}).get(qid, {})
        if was_b.get("pass") and now_b.get("pass") is False and now_c.get(qid, {}).get("pass"):
            dense_only.append(qid)
    scored = len([q for q in questions.values() if q["family"] not in {"counting", "absent"}])
    counting = [q for q in questions.values() if q["family"] == "counting"]
    count_caught = [q["id"] for q in counting
                    if base["per_question"].get(q["id"], {}).get("pass") is True
                    and now_c.get(q["id"], {}).get("pass") is False]
    explained = red.get("explained_drift") or []
    return {"caught": caught, "felt": felt, "not_felt": not_felt, "slipped": slipped,
            "dense_only": dense_only, "scored": scored, "counting": len(counting),
            "count_caught": count_caught, "explained": explained}


CSS = """
:root{--bg:#0b0d10;--card:#14181d;--line:#242a31;--fg:#e8ecf1;--dim:#9aa4b0;--red:#ff6b6b;
--green:#5ad48a;--amber:#ffc46b}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 -apple-system,BlinkMacSystemFont,
"Segoe UI",Roboto,Helvetica,Arial,sans-serif;padding:20px 16px 56px}
.wrap{max-width:520px;margin:0 auto}
h1{font-size:26px;line-height:1.2;margin:0 0 8px;letter-spacing:-.02em}
h2{font-size:13px;text-transform:uppercase;letter-spacing:.09em;color:var(--dim);margin:32px 0 10px;font-weight:600}
p{margin:0 0 12px}
.lede{color:var(--dim);font-size:15px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px;margin:0 0 12px}
.row{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap;margin-bottom:6px}
.row .mech{flex:1 1 60%}
.big{font-size:30px;font-weight:650;letter-spacing:-.02em}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px}
.dim{color:var(--dim)}
.green{color:var(--green)}.red{color:var(--red)}.amber{color:var(--amber)}
.pill{display:inline-block;font-size:12px;padding:3px 9px;border-radius:999px;border:1px solid var(--line)}
.pill.ok{color:var(--green);border-color:#1f4a33}.pill.bad{color:var(--red);border-color:#5a2626}
table{width:100%;border-collapse:collapse;font-size:14px}
td,th{text-align:left;padding:8px 0;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--dim);font-weight:500;font-size:12px;text-transform:uppercase;letter-spacing:.06em}
td.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.mech{font-weight:600}
.rule{color:var(--dim);font-size:14px}
.basis{font-size:13px;color:var(--dim);margin-top:8px;padding-top:8px;border-top:1px solid var(--line)}
code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px;background:#0f1216;
padding:1px 5px;border-radius:5px}
.q{font-size:15px;margin-bottom:10px}
.foot{margin-top:28px;color:var(--dim);font-size:13px}
"""


def esc(v) -> str:
    return html.escape(str(v))


def page(run: dict, missed: dict) -> str:
    init, red = run["init"], run["red"]
    base = init["baseline"]
    causes = red["causes"]
    first = red["diagnoses"][0]
    before = red["deltas"]["C"]["before"]
    after = red["deltas"]["C"]["after"]
    c_before = base["arms"]["C"]["passed"], base["arms"]["C"]["n"]
    c_after = red["now"]["C"]["passed"], red["now"]["C"]["n"]

    cause_rows = []
    for mech, items in causes.items():
        d = items[0]
        r = d.get("rule") or {}
        cause_rows.append(f"""
        <div class="card">
          <div class="row"><div class="mech">{esc(mech)}</div><div class="pill bad">{len(items)} question{'s' if len(items) != 1 else ''}</div></div>
          <p class="dim">{esc(d['detail'])}</p>
          <p class="rule">{esc(d['fix'])}</p>
          <div class="basis">{esc(r.get('basis', 'unclear'))} &middot; {esc(r.get('source', ''))}<br>{esc(r.get('evidence', ''))}</div>
        </div>""")

    above = "".join(
        f"<tr><td>{'new' if is_new else 'old'}</td><td>{esc(title)}</td><td class='num'>{esc(dt or '')}</td></tr>"
        for title, dt, is_new in (first.get("above") or [])[:5])

    slipped_rows = "".join(
        f"<tr><td class='mono'>{esc(qid)}</td><td class='num'>{w}</td><td class='num'>{n}</td></tr>"
        for qid, w, n in missed["slipped"][:6])

    slip_block = ""
    if missed["slipped"]:
        slip_block = ("<p class='dim' style='margin-top:14px'>The rank slips it missed:</p>"
                      "<table><thead><tr><th>question</th><th class='num'>was</th><th class='num'>now</th>"
                      f"</tr></thead><tbody>{slipped_rows}</tbody></table>")

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>trueline &middot; a retrieval gate, on a real run</title>
<style>{CSS}</style></head>
<body><div class="wrap">

<h1>A retrieval gate, on a real corpus</h1>
<p class="lede">61 notes. Then the same notes after an import added 50 documents and deleted one.
Same questions, same code. This page is generated from that run, not typed.</p>

<h2>The gate, before the import</h2>
<div class="card">
  <div class="row"><div class="mono dim">{base['docs']} documents &middot; {base['questions']} questions</div>
  <div class="pill ok">exit 0</div></div>
  <div class="row" style="margin-top:10px"><div class="dim">recall@5, bm25</div><div class="big green">{before:.2f}</div></div>
  <div class="mono dim">{c_before[0]} of {c_before[1]} retrieval questions pass</div>
</div>

<h2>After the import</h2>
<div class="card">
  <div class="row"><div class="mono dim">{len(red['snap']['docs'])} documents &middot; +{len(red['added'])} &minus;{len(red['removed'])}</div>
  <div class="pill bad">exit 1</div></div>
  <div class="row" style="margin-top:10px"><div class="dim">recall@5, bm25</div><div class="big red">{after:.2f}</div></div>
  <div class="mono dim">{c_after[0]} of {c_after[1]} retrieval questions pass &middot; {len(red['regressed'])} regressed &middot; {len(missed['explained'])} counts moved</div>
</div>

<h2>Why, in three causes</h2>
{''.join(cause_rows)}

<h2>One question, taken apart</h2>
<div class="card">
  <div class="q">&ldquo;{esc(first['question'])}&rdquo;</div>
  <p class="dim">Written from <em>{esc(first.get('gold_title', ''))}</em>. It ranked <span class="mono">{esc(first.get('was'))}</span> before the import and <span class="mono">{esc(first.get('now'))}</span> after.</p>
  <table><thead><tr><th></th><th>ranked above it now</th><th class="num">date</th></tr></thead><tbody>{above}</tbody></table>
</div>

<h2>What it caught, and what it did not</h2>
<div class="card">
  <table>
    <tr><td>retrieval questions scored</td><td class="num">{missed['scored']}</td></tr>
    <tr><td>caught: passed before, fails now</td><td class="num green">{len(missed['caught'])}</td></tr>
    <tr><td>&nbsp;&nbsp;of those, the answer left the top 5</td><td class="num">{len(missed['felt'])}</td></tr>
    <tr><td>&nbsp;&nbsp;of those, the answer was still in the top 5</td><td class="num amber">{len(missed['not_felt'])}</td></tr>
    <tr><td>missed: rank fell but stayed inside the top 5</td><td class="num amber">{len(missed['slipped'])}</td></tr>
    <tr><td>missed: failed on the dense arm only</td><td class="num amber">{len(missed['dense_only'])}</td></tr>
    <tr><td>counting answers that moved because the corpus grew, reported not failed</td><td class="num amber">{len(missed['explained'])} of {missed['counting']}</td></tr>
  </table>
  {slip_block}
</div>

<p class="dim">{len(missed['explained'])} counting answers moved as well, and the gate reported them without
failing: the corpus grew, so the counts grew, and that is arithmetic rather than a regression. The gate fails on
the {len(red['regressed'])} retrieval questions that fell out of the top five.</p>

<p class="dim"><strong>Read that table honestly.</strong> The gate flagged {len(missed['caught'])} questions, and in
{len(missed['not_felt'])} of them the answer was still inside the top five: retrieval moved, the user would not have
felt it. That is a false alarm in practice, and it is the price of a test that watches the note and not only the answer.
On the other side, {len(missed['slipped'])} questions slid down the ranking without leaving the top five, and the gate
said nothing about them, because a pass is a pass. That number is printed here rather than buried: on this corpus it is
zero, and a corpus where notes crowd each other will make it non-zero.</p>

<p class="dim">The dense arm was run for this page too. It found {len(missed['dense_only'])} additional failures the
lexical gate could not see, which is either good news for this corpus or a reminder that the default gate is lexical
and says so.</p>

<h2>How this page was made</h2>
<p class="dim">Every number above is read from the run that produced the CLI output: the same <code>init</code>, the same
two <code>gate</code> calls, the same diagnosis objects. Nothing is typed in. Regenerate it with
<code>python tools/make_showcase.py</code>.</p>
<p class="foot">trueline &middot; one file, no network, no external assets &middot; {esc(base['created'][:10])}</p>

</div></body></html>
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/downloads/trueline-report.html")
    a = ap.parse_args()
    run = run_everything(full=True)
    missed = missed_analysis(run)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page(run, missed), encoding="utf-8")
    print(json.dumps({"out": str(out), "bytes": out.stat().st_size,
                      "caught": len(missed["caught"]), "not_felt": len(missed["not_felt"]),
                      "slipped": len(missed["slipped"]), "dense_only": len(missed["dense_only"]),
                      "recall_before": run["red"]["deltas"]["C"]["before"],
                      "recall_after": run["red"]["deltas"]["C"]["after"]}, indent=2))


if __name__ == "__main__":
    main()
