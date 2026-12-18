"""A gate verdict a human can read: one dark HTML page, and a Markdown summary for a PR.

Both are built from the same `gate()` result the terminal prints, so the three views cannot
disagree. No external assets, no scripts, no fonts to fetch: one file you can open from a
CI artifact or attach to an email.
"""
from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path
from typing import Any

from . import __version__

CSS = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; padding: 40px 24px; background: #0d1117; color: #e6edf3;
       font: 15px/1.6 ui-sans-serif, -apple-system, "Segoe UI", Roboto, sans-serif; }
main { max-width: 940px; margin: 0 auto; }
h1 { font-size: 22px; margin: 0 0 4px; letter-spacing: -0.01em; }
h2 { font-size: 15px; text-transform: uppercase; letter-spacing: 0.08em; color: #8b949e;
     margin: 36px 0 12px; font-weight: 600; }
.muted { color: #8b949e; }
.banner { border-radius: 10px; padding: 18px 20px; margin: 24px 0 8px; border: 1px solid; }
.pass { background: #0f2a1d; border-color: #238636; }
.fail { background: #2d1214; border-color: #da3633; }
.banner .verdict { font-size: 19px; font-weight: 650; }
.banner .why { margin-top: 6px; color: #c9d1d9; }
table { width: 100%; border-collapse: collapse; margin-top: 8px; font-variant-numeric: tabular-nums; }
th { text-align: left; font-size: 12px; text-transform: uppercase; letter-spacing: 0.06em;
     color: #8b949e; border-bottom: 1px solid #30363d; padding: 6px 10px 6px 0; font-weight: 600; }
td { padding: 7px 10px 7px 0; border-bottom: 1px solid #21262d; }
td.num { text-align: right; }
.fail-text { color: #ff7b72; font-weight: 600; }
.ok-text { color: #3fb950; }
code, .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13px; }
.card { border: 1px solid #30363d; border-radius: 10px; padding: 16px 18px; margin: 12px 0;
        background: #11161d; }
.card .q { font-weight: 600; }
.kv { display: grid; grid-template-columns: 92px 1fr; gap: 4px 14px; margin-top: 10px; }
.kv dt { color: #8b949e; font-size: 13px; }
.kv dd { margin: 0; }
footer { margin-top: 44px; color: #6e7681; font-size: 13px; }
"""


def _e(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _delta(value: float) -> str:
    return f"{value:+.2f}"


def to_html(g: dict[str, Any], folder: str = "", title: str = "trueline gate") -> str:
    passed = not g.get("failed")
    arms = g.get("now", {})
    base = g.get("baseline", {})
    banner_class = "pass" if passed else "fail"
    verdict = "Passed" if passed else "Failed"

    if passed:
        why = "No question changed state, or nothing changed enough to be told apart from noise."
    else:
        parts = []
        for line in g.get("failures", []):
            parts.append(_e(line))
        if not parts:
            parts = [f"{len(g.get('regressed', []))} questions regressed"]
        why = "<br>".join(parts)

    k = g.get("k") or (g.get("baseline") or {}).get("k") or 5
    arm_rows = []
    for arm, name in g.get("arms", []):
        now = arms.get(arm, {})
        before = base.get("arms", {}).get(arm, {}).get("recall@k")
        after = now.get("recall@k")
        if before is None or after is None:
            continue
        drop = after - before
        verdict_cell = ('<span class="fail-text">FAIL</span>' if drop < -g.get("tolerance", 0.05)
                        else '<span class="ok-text">ok</span>')
        arm_rows.append(
            f"<tr><td class='mono'>{_e(arm)}</td><td>{_e(name)}</td>"
            f"<td class='num'>{before:.2f}</td><td class='num'>{after:.2f}</td>"
            f"<td class='num'>{_delta(drop)}</td><td>{verdict_cell}</td></tr>")

    paired = g.get("paired") or {}
    lines_out = []
    for arm, pv in paired.items():
        if pv.get("discordant"):
            lines_out.append(f"arm {arm}: {pv.get('regressed', 0)} broke, {pv.get('recovered', 0)} "
                             f"recovered of {pv.get('discordant', 0)} questions that changed state, "
                             f"p={pv.get('p', 0):.3f} (alpha {pv.get('alpha', 0.05)})")
        else:
            lines_out.append(f"arm {arm}: no question changed state")
    paired_line = "<br>".join(_e(x) for x in lines_out) or "no question changed state"

    cards = []
    for d in (g.get("diagnoses") or [])[:8]:
        rule = d.get("rule") or {}
        if not isinstance(rule, dict):
            rule = {}
        evidence = rule.get("evidence") or d.get("basis") or ""
        source = rule.get("source") or ""
        cards.append(f"""
      <div class="card">
        <div class="q mono">{_e(d.get('id'))}</div>
        <div class="muted">{_e(d.get('question', ''))}</div>
        <dl class="kv">
          <dt>cause</dt><dd>{_e(d.get('mechanism', 'unclear'))}</dd>
          <dt>detail</dt><dd>{_e(d.get('detail', ''))}</dd>
          <dt>fix</dt><dd>{_e(rule.get('fix', d.get('fix', '')))}</dd>
          <dt>basis</dt><dd class="muted">{_e(evidence)}</dd>
          <dt>source</dt><dd class="muted">{_e(source)}</dd>
        </dl>
      </div>""")

    latency = g.get("latency") or {}
    latency_line = ""
    if latency.get("ratio") is not None:
        latency_line = (f"median retrieval {latency['baseline_ms']:.2f} ms to "
                        f"{latency['now_ms']:.2f} ms ({latency['ratio']:.2f}x)")

    generated = datetime.now().strftime("%Y-%m-%d %H:%M")
    version = g.get("version") or __version__
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(title)}</title><style>{CSS}</style></head>
<body><main>
  <h1>{_e(title)}</h1>
  <div class="muted mono">{_e(folder)}</div>

  <div class="banner {banner_class}">
    <div class="verdict">{verdict}</div>
    <div class="why">{why}</div>
  </div>

  <h2>The corpus</h2>
  <table>
    <tr><th>baseline</th><td class="mono">{_e(base.get('created', '?'))}, {_e(base.get('docs', '?'))} documents, digest {_e(base.get('digest', '?'))}</td></tr>
    <tr><th>now</th><td class="mono">{len(g.get('snap', {}).get('docs', []))} documents, digest {_e(g.get('snap', {}).get('digest', '?'))}</td></tr>
    <tr><th>added / removed</th><td class="mono">+{len(g.get('added', []))} / -{len(g.get('removed', []))}</td></tr>
  </table>

  <h2>Arms</h2>
  <table>
    <tr><th>arm</th><th>retriever</th><th class="num">recall@{k} before</th><th class="num">now</th><th class="num">change</th><th></th></tr>
    {''.join(arm_rows)}
  </table>

  <h2>Paired test</h2>
  <p>{_e(paired_line)}</p>

  <h2>What broke, and what to do</h2>
  {''.join(cards) if cards else '<p class="muted">Nothing to explain.</p>'}

  <footer>
    {_e(latency_line)}<br>
    Generated by trueline {_e(version)} on {_e(generated)}. No model, no network.
  </footer>
</main></body></html>
"""


def to_markdown(g: dict[str, Any], folder: str = "") -> str:
    """A compact PR comment. GitHub renders this; the HTML goes as an artifact."""
    passed = not g.get("failed")
    icon = "✅" if passed else "❌"
    lines = [f"## {icon} trueline gate: {'passed' if passed else 'failed'}",
             "", f"`{folder}`" if folder else ""]
    base = g.get("baseline", {})
    snap = g.get("snap", {})
    lines += ["", f"Corpus: {base.get('docs', '?')} documents at the baseline, "
                  f"{len(snap.get('docs', []))} now (+{len(g.get('added', []))}, "
                  f"-{len(g.get('removed', []))}).", ""]

    rows = ["| arm | before | now | change |", "|---|---|---|---|"]
    for arm, name in g.get("arms", []):
        before = base.get("arms", {}).get(arm, {}).get("recall@k")
        after = g.get("now", {}).get(arm, {}).get("recall@k")
        if before is None or after is None:
            continue
        rows.append(f"| {arm} {name} | {before:.2f} | {after:.2f} | {_delta(after - before)} |")
    lines += rows

    for arm, pv in (g.get("paired") or {}).items():
        if pv.get("discordant"):
            lines += ["", f"Paired test, arm {arm}: {pv.get('regressed', 0)} broke, "
                          f"{pv.get('recovered', 0)} recovered of {pv.get('discordant', 0)} "
                          f"changed questions, p={pv.get('p', 0):.3f}."]

    for d in (g.get("diagnoses") or [])[:5]:
        rule = d.get("rule") if isinstance(d.get("rule"), dict) else {}
        lines += ["", f"**`{d.get('id')}`** {d.get('question', '')}",
                  f"- cause: {d.get('mechanism', 'unclear')}",
                  f"- fix: {rule.get('fix', '')}"]

    if g.get("failed"):
        lines += ["", "Re-run locally: `trueline gate --folder <path>`."]
    return "\n".join(line for line in lines if line is not None)


def write(g: dict[str, Any], path: str | Path, folder: str = "") -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.suffix.lower() in {".md", ".markdown"}:
        p.write_text(to_markdown(g, folder), encoding="utf-8")
    else:
        p.write_text(to_html(g, folder), encoding="utf-8")
    return p
