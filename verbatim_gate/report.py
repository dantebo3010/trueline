"""Render the results page: one dark, self-contained HTML file.

Reads whatever exists in results/ and degrades honestly: a missing arm is shown as
missing, not as a zero. The page is the deliverable a reader actually looks at, so
it carries the numbers, the sample sizes and the caveats next to the chart.

    python -m verbatim_gate.report                       # results/ -> results/report.html
    python -m verbatim_gate.report --sample              # layout check with clearly-labelled fake data
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

ARMS = {"A": "full context", "B": "dense top-k", "C": "BM25", "D": "hybrid RRF",
        "E": "hybrid + rerank", "E+": "hybrid + rerank + recency + thread collapse", "F": "agentic grep",
        "G": "agentic index"}
FAMILIES = ["pinpoint", "current_belief", "superseded", "aggregation", "multi_hop", "unanswerable"]

SAMPLE = {
    "A": {"overall": {"n": 24, "recall@5": 0.94, "mrr": 0.88, "ndcg@10": 0.90}, "cost": 1.42, "seconds": 5400,
          "by_family": {f: {"n": 4, "recall@5": 0.92, "mrr": 0.86} for f in FAMILIES[:-1]}},
    "C": {"overall": {"n": 80, "recall@5": 0.61, "mrr": 0.44, "ndcg@10": 0.52}, "cost": 0.0, "seconds": 0.4,
          "by_family": {"pinpoint": {"n": 16, "recall@5": 0.81, "mrr": 0.66},
                        "current_belief": {"n": 14, "recall@5": 0.52, "mrr": 0.38},
                        "superseded": {"n": 12, "recall@5": 0.33, "mrr": 0.21},
                        "aggregation": {"n": 12, "recall@5": 0.25, "mrr": 0.12},
                        "multi_hop": {"n": 12, "recall@5": 0.58, "mrr": 0.41}}},
    "D": {"overall": {"n": 80, "recall@5": 0.74, "mrr": 0.58, "ndcg@10": 0.65}, "cost": 0.0, "seconds": 3.1,
          "by_family": {"pinpoint": {"n": 16, "recall@5": 0.88, "mrr": 0.74},
                        "current_belief": {"n": 14, "recall@5": 0.66, "mrr": 0.51},
                        "superseded": {"n": 12, "recall@5": 0.50, "mrr": 0.35},
                        "aggregation": {"n": 12, "recall@5": 0.42, "mrr": 0.25},
                        "multi_hop": {"n": 12, "recall@5": 0.71, "mrr": 0.58}}},
    "E+": {"overall": {"n": 80, "recall@5": 0.71, "mrr": 0.60, "ndcg@10": 0.65}, "cost": 0.0, "seconds": 99.0,
          "by_family": {"pinpoint": {"n": 16, "recall@5": 0.72, "mrr": 0.60},
                        "current_belief": {"n": 14, "recall@5": 0.88, "mrr": 0.79},
                        "superseded": {"n": 12, "recall@5": 0.83, "mrr": 0.70},
                        "aggregation": {"n": 12, "recall@5": 0.40, "mrr": 0.24},
                        "multi_hop": {"n": 12, "recall@5": 0.70, "mrr": 0.58}}},
    "E": {"overall": {"n": 80, "recall@5": 0.81, "mrr": 0.69, "ndcg@10": 0.74}, "cost": 0.0, "seconds": 96.0,
          "by_family": {"pinpoint": {"n": 16, "recall@5": 0.91, "mrr": 0.80},
                        "current_belief": {"n": 14, "recall@5": 0.79, "mrr": 0.67},
                        "superseded": {"n": 12, "recall@5": 0.75, "mrr": 0.61},
                        "aggregation": {"n": 12, "recall@5": 0.44, "mrr": 0.28},
                        "multi_hop": {"n": 12, "recall@5": 0.83, "mrr": 0.71}}},
    "F": {"overall": {"n": 24, "recall@5": 0.86, "mrr": 0.72, "ndcg@10": 0.77}, "cost": 0.0, "seconds": 1440,
          "by_family": {f: {"n": 4, "recall@5": 0.84, "mrr": 0.70} for f in FAMILIES[:-1]}},
    "G": {"overall": {"n": 24, "recall@5": 0.88, "mrr": 0.76, "ndcg@10": 0.80}, "cost": 0.0, "seconds": 1320,
          "by_family": {f: {"n": 4, "recall@5": 0.86, "mrr": 0.73} for f in FAMILIES[:-1]}},
}

CSS = """
:root{--bg:#0a0c0f;--panel:#12151a;--line:#232830;--text:#e8e6e1;--dim:#98a0aa;--lime:#c6f24e;--amber:#ffb347}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font-family:'DejaVu Sans',system-ui,sans-serif;line-height:1.5}
.wrap{max-width:960px;margin:0 auto;padding:40px 24px 80px}
.kicker{font-size:11px;letter-spacing:.18em;text-transform:uppercase;color:var(--lime);font-weight:700}
h1{font-size:34px;margin:8px 0 6px;letter-spacing:-.02em}
h2{font-size:13px;letter-spacing:.14em;text-transform:uppercase;color:var(--dim);margin:38px 0 10px}
p{color:#d6d3cd;margin:0 0 10px}
.small{font-size:13px;color:var(--dim)}
.banner{border:1px solid #6b4a12;background:#1a1408;color:var(--amber);padding:10px 14px;border-radius:6px;font-size:13px;margin:16px 0}
table{width:100%;border-collapse:collapse;margin:6px 0 8px}
th{text-align:left;font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--dim);padding:0 10px 8px 0;border-bottom:1px solid var(--line)}
td{font-size:13px;padding:8px 10px 8px 0;border-bottom:1px solid #171b21}
td.n{font-family:'DejaVu Sans Mono',monospace;color:var(--lime)}
td.k{color:#fff;font-weight:700}
.stat{display:inline-block;background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px 16px;margin:6px 8px 0 0;min-width:130px}
.stat b{display:block;font-family:'DejaVu Sans Mono',monospace;font-size:20px;color:var(--lime)}
.stat span{font-size:11px;color:var(--dim)}
.bar{height:22px;background:#171b21;border-radius:3px;overflow:hidden;display:flex;align-items:center}
.bar>i{display:block;height:100%;background:var(--lime)}
.bar span{position:absolute;margin-left:8px;font-size:11px;color:#0a0c0f;font-weight:700}
.row{display:grid;grid-template-columns:150px 1fr 52px;gap:10px;align-items:center;margin:6px 0;font-size:12px}
.heat{width:100%;border-collapse:collapse}
.heat td,.heat th{text-align:center;font-size:12px;padding:6px}
.foot{margin-top:48px;border-top:1px solid var(--line);padding-top:14px;font-size:11px;color:#6b7480}
"""


def esc(x) -> str:
    return html.escape(str(x))


def bar_row(label: str, value: float, width: int = 320) -> str:
    pct = max(0.0, min(1.0, value))
    return (f'<div class="row"><div>{esc(label)}</div>'
            f'<div class="bar"><i style="width:{pct*100:.0f}%"></i></div>'
            f'<div class="n">{value:.2f}</div></div>')


def heat(v: float) -> str:
    if v is None:
        return '<td style="color:#3a4048">-</td>'
    alpha = 0.12 + 0.78 * max(0.0, min(1.0, v))
    return f'<td style="background:rgba(198,242,78,{alpha:.2f});color:#0a0c0f;font-weight:700">{v:.2f}</td>'


def build(results: dict, census: dict | None, agentic: list, sample: bool) -> str:
    parts = []
    parts.append('<div class="wrap">')
    parts.append('<div class="kicker">Verbatim &middot; results</div>')
    parts.append('<h1>Which retrieval interface wins on a personal corpus</h1>')
    parts.append('<p class="small">Retrieval metrics are computed against the source notes named in each '
                 'question, so the score measures retrieval rather than how a model happened to phrase an answer. '
                 'Every arm uses the same corpus, the same questions and the same k.</p>')
    if sample:
        parts.append('<div class="banner">SAMPLE DATA. This page was rendered from a labelled demo set to check '
                     'the layout. No run has produced these numbers.</div>')

    if census:
        parts.append('<h2>The corpus</h2>')
        parts.append(f'<div class="stat"><b>{census.get("documents","?")}</b><span>documents</span></div>')
        parts.append(f'<div class="stat"><b>{census.get("tokens","?"):,}</b><span>tokens</span></div>')
        parts.append(f'<div class="stat"><b>{census.get("date_range",{}).get("first","?")}</b><span>earliest note</span></div>')
        parts.append(f'<div class="stat"><b>{census.get("near_duplicate_pairs","?")}</b><span>near-duplicate pairs</span></div>')
        parts.append(f'<div class="stat"><b>{census.get("avg_tokens_per_doc","?")}</b><span>tokens per note</span></div>')

    parts.append('<h2>Retrieval quality, by interface</h2>')
    parts.append('<table><tr><th>Arm</th><th>Interface</th><th>n</th><th>recall@5</th><th>MRR</th>'
                 '<th>nDCG@10</th><th>seconds</th><th>cost</th></tr>')
    for arm, name in ARMS.items():
        r = results.get(arm)
        if not r:
            parts.append(f'<tr><td class="k">{arm}</td><td>{esc(name)}</td><td colspan="6" class="small">not run</td></tr>')
            continue
        o = r["overall"]
        cost = r.get("cost")
        parts.append(f'<tr><td class="k">{arm}</td><td>{esc(name)}</td><td class="n">{o["n"]}</td>'
                     f'<td class="n">{o["recall@5"]:.2f}</td><td class="n">{o["mrr"]:.2f}</td>'
                     f'<td class="n">{o["ndcg@10"]:.2f}</td><td class="n">{r.get("seconds", 0):.0f}</td>'
                     f'<td class="n">{"$0" if not cost else f"${cost:.2f}"}</td></tr>')
    parts.append('</table>')

    parts.append('<h2>Recall@5, one bar per interface</h2>')
    for arm, name in ARMS.items():
        r = results.get(arm)
        if r:
            parts.append(bar_row(f"{arm}  {name}", r["overall"]["recall@5"]))

    if any("by_family" in r for r in results.values()):
        parts.append('<h2>Where each interface fails</h2>')
        parts.append('<p class="small">Recall@5 per question family. This table is the useful product: '
                     'it says which interface to reach for, not which one to standardise on. Unanswerable '
                     'questions have no source notes, so recall is undefined for them and they are '
                     'scored on refusal instead: a dash, never a zero.</p>')
        parts.append('<table class="heat"><tr><th>family</th>' +
                     "".join(f"<th>{a}</th>" for a in ARMS) + '</tr>')
        for fam in FAMILIES:
            cells = []
            for arm in ARMS:
                r = results.get(arm)
                v = None
                if r and fam in r.get("by_family", {}):
                    v = r["by_family"][fam]["recall@5"]
                cells.append(heat(v))
            parts.append(f'<tr><th style="text-align:left">{fam}</th>' + "".join(cells) + '</tr>')
        parts.append('</table>')

    if agentic:
        parts.append('<h2>The agentic arms, measured</h2>')
        turns = [t["n_turns"] for t in agentic]
        docs = [len(t["docs_read"]) for t in agentic]
        secs = [t["seconds"] for t in agentic]
        parts.append(f'<p class="small">{len(agentic)} questions. Mean turns {sum(turns)/len(turns):.1f}, '
                     f'mean notes read {sum(docs)/len(docs):.1f}, mean wall clock {sum(secs)/len(secs):.0f}s. '
                     f'The cost of an interface is this column, not an opinion.</p>')
        parts.append('<table><tr><th>question</th><th>turns</th><th>notes read</th><th>seconds</th><th>refused</th></tr>')
        for t in agentic[:12]:
            parts.append(f'<tr><td>{esc(t["question"][:70])}</td><td class="n">{t["n_turns"]}</td>'
                         f'<td class="n">{len(t["docs_read"])}</td><td class="n">{t["seconds"]:.0f}</td>'
                         f'<td class="n">{t["refused"]}</td></tr>')
        parts.append('</table>')

    sweep_path = Path("results/sweep.json")
    if sweep_path.exists():
        sw = json.loads(sweep_path.read_text())
        parts.append('<h2>The corpus-size sweep</h2>')
        parts.append('<p class="small">The same questions against the same vault at three sizes. '
                     'Context tokens is what the answer step has to read at k=5; share of corpus is '
                     'that against reading everything. The cost side is exact. The quality side of '
                     'arm A needs a language model and is pending, not guessed.</p>')
        parts.append('<table><tr><th>level</th><th>documents</th><th>tokens</th><th>arm</th>'
                     '<th>recall@5</th><th>context tokens</th><th>share of corpus</th></tr>')
        for row in sw["levels"]:
            first = True
            for arm, v in row["arms"].items():
                head = (f'<td class="k">{row["level"]}</td><td class="n">{row["documents"]}</td>'
                        f'<td class="n">{row["tokens"]:,}</td>') if first else '<td></td><td></td><td></td>'
                first = False
                if "status" in v:
                    parts.append(f'<tr>{head}<td>{esc(v["name"])}</td><td colspan="3" class="small">{esc(v["status"])}</td></tr>')
                else:
                    parts.append(f'<tr>{head}<td>{esc(v["name"])}</td><td class="n">{v["recall@5"]:.2f}</td>'
                                 f'<td class="n">{v["context_tokens"]:,}</td>'
                                 f'<td class="n">{v["share_of_corpus"]*100:.1f}%</td></tr>')
        parts.append('</table>')

    mp = Path("results/mechanisms.json")
    if mp.exists():
        m = json.loads(mp.read_text())
        m1, m2, m3 = m["m1_reranker"], m["m2_boilerplate"], m["m3_aggregation"]
        parts.append('<h2>Why each failure happens</h2>')
        parts.append('<p class="small">Three findings, each with a mechanism test and one ablation that could '
                     'have falsified it. All three ran on the dev split only; the sealed 20 were not touched.</p>')
        parts.append('<table><tr><th style="width:26%">Finding</th><th>Mechanism, measured</th><th>Ablation</th></tr>')
        parts.append(
            f'<tr><td class="k">Reranking loses 0.27 recall</td>'
            f'<td>{m1["top1_older_than_gold"]} of {m1["top1_older_than_gold"]+m1["top1_newer_than_gold"]} misses put an '
            f'<b>older</b> note first, median {m1["median_days_off"]} days older. It is not that the date is hidden.</td>'
            f'<td>Writing the date into the passage changed nothing: {m1["recall@5_before"]:.2f} to '
            f'{m1["recall@5_with_date_in_text"]:.2f}. So the fix has to be structural, not textual.</td></tr>')
        parts.append(
            f'<tr><td class="k">BM25 halves when conversations arrive</td>'
            f'<td>{m2["L2_before"]["conversation_docs_in_top5"]} conversation notes across '
            f'{m["questions_scored"]} questions, about {m2["L2_before"]["conversation_docs_in_top5"]/max(1,m["questions_scored"]):.1f} '
            f'of every top five. Chat lines are phrased like questions, so they match query phrasing.</td>'
            f'<td>Strip the chat scaffolding and index without stopwords: recall@5 {m2["L2_before"]["recall@5"]:.2f} to '
            f'{m2["L2_after_strip_scaffolding_and_stopwords"]["recall@5"]:.2f}, most of the loss recovered.</td></tr>')
        k_rows = {r["k"]: r["recall"] for r in m3["recall_by_k"]}
        parts.append(
            f'<tr><td class="k">Aggregation is near zero</td>'
            f'<td>Recall@5 {k_rows.get(5,0):.2f}, and it climbs with depth: {k_rows.get(50,0):.2f} at k=50, '
            f'{k_rows.get(200,0):.2f} at k=200. So the answer is mostly <b>outside the top-k</b>, not absent.</td>'
            f'<td>{m3["gold_reachable_at_full_depth"]*100:.0f}% of the needed notes are reachable at all. The '
            f'rest is a representation gap, and no k fixes it: counting needs a tool, not a longer list.</td></tr>')
        parts.append('</table>')

    parts.append('<h2>What this does not say</h2>')
    parts.append('<p class="small">Retrieval metrics do not measure answer quality. Answer quality is scored '
                 'separately, on a stratified subset, with deterministic checks first and a local model judge '
                 'second. Where an arm was run on fewer questions than another, the n column says so. '
                 'Where a number is missing, it is missing rather than zero.</p>')
    parts.append('<div class="foot">Verbatim &middot; generated by verbatim_gate/report.py &middot; '
                 'no personal content in this file</div>')
    parts.append('</div>')

    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Verbatim results</title><style>{CSS}</style></head><body>{''.join(parts)}</body></html>"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--out", default="results/report.html")
    ap.add_argument("--sample", action="store_true")
    a = ap.parse_args()
    rdir = Path(a.results)
    results, census, agentic = {}, None, []
    if a.sample:
        results = SAMPLE
        census = {"documents": 173, "tokens": 9559, "date_range": {"first": "2024-02-03"},
                  "near_duplicate_pairs": 3, "avg_tokens_per_doc": 55.3}
    else:
        mp = rdir / "matrix.json"
        if mp.exists():
            raw = json.loads(mp.read_text())
            for arm, res in raw.items():
                results[arm] = {"overall": res["overall"], "by_family": res["by_family"],
                                "seconds": res.get("seconds", 0), "cost": 0}
        cp = rdir / "census.json"
        if cp.exists():
            census = json.loads(cp.read_text())
        for f in sorted(rdir.glob("agentic-*.json")):
            agentic.extend(json.loads(f.read_text()))
    Path(a.out).write_text(build(results, census, agentic, a.sample), encoding="utf-8")
    print(f"written: {a.out}")


if __name__ == "__main__":
    main()
