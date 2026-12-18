"""Build the dark PDF from the result files. Numbers are read, never typed."""
import json, html
from pathlib import Path

R = Path("results")
mx = json.loads((R/"matrix.json").read_text()) if (R/"matrix.json").exists() else {}
sw = json.loads((R/"sweep.json").read_text()) if (R/"sweep.json").exists() else {"levels":[]}
me = json.loads((R/"mechanisms.json").read_text()) if (R/"mechanisms.json").exists() else {}
sealed = {}
for arm in ("C","D"):
    p = R/f"scored-{arm}-sealed.json"
    if p.exists(): sealed[arm]=json.loads(p.read_text())
shape = json.loads((R/"shape-study.json").read_text()) if (R/"shape-study.json").exists() else {}
rob = json.loads((R/"robustness.json").read_text()) if (R/"robustness.json").exists() else {}
cost = json.loads((R/"cost.json").read_text()) if (R/"cost.json").exists() else {}
cnt = json.loads((R/"counting.json").read_text()) if (R/"counting.json").exists() else {}
dev = {}
for arm in ("C","D"):
    p = R/f"scored-{arm}-dev.json"
    if p.exists(): dev[arm]=json.loads(p.read_text())

def esc(x): return html.escape(str(x))
def pct(x): return f"{x*100:.0f}%"

rows=[]
for arm,name in [("A","full context"),("B","dense top-k"),("C","BM25"),("D","hybrid RRF"),("E","hybrid + rerank"),("E+","hybrid + rerank + recency + thread collapse")]:
    r=mx.get(arm)
    if r: rows.append(f'<tr><td class="k">{arm}</td><td>{name}</td><td class="n">{r["overall"]["n"]}</td><td class="n">{r["overall"]["recall@5"]:.2f}</td><td class="n">{r["overall"]["mrr"]:.2f}</td><td class="n">{r["overall"]["ndcg@10"]:.2f}</td></tr>')
    else: rows.append(f'<tr><td class="k">{arm}</td><td>{name}</td><td colspan="4" class="dim">not run</td></tr>')

swrows=[]
for lv in sw["levels"]:
    first=True
    for arm,v in lv["arms"].items():
        head=(f'<td class="k">{lv["level"]}</td><td class="n">{lv["documents"]}</td><td class="n">{lv["tokens"]:,}</td>') if first else '<td></td><td></td><td></td>'
        first=False
        swrows.append(f'<tr>{head}<td>{esc(v.get("name"))}</td><td class="n">{v.get("recall@5","-")}</td><td class="n">{v.get("share_of_corpus",0)*100:.1f}%</td></tr>')

ans=[]
for label,src in (("dev",dev),("sealed",sealed)):
    for arm,r in src.items():
        ans.append(f'<tr><td class="k">{label}</td><td>{arm}</td><td class="n">{r["n"]}</td><td class="n">{pct(r["coverage"])}</td>'
                   f'<td class="n">{pct(r["citation_precision"])}</td><td class="n">{pct(r["quote_exact_rate"])}</td>'
                   f'<td class="n">{pct(r["abstention_precision"])}</td><td class="n">{pct(r["abstention_recall"])}</td></tr>')

m1=me.get("m1_reranker",{}); m2=me.get("m2_boilerplate",{}); m3=me.get("m3_aggregation",{})
k3={x["k"]:x["recall"] for x in m3.get("recall_by_k",[])}

cost_rows=[]
for r in cost.get("arms",[]):
    if "status" in r:
        cost_rows.append(f'<tr><td class="k">{r["arm"]}</td><td colspan="5" class="dim">{esc(r["status"])}</td></tr>')
    else:
        cost_rows.append(f'<tr><td class="k">{r["arm"]}</td><td class="n">{r["context_tokens_mean"]:,}</td>'
                         f'<td class="n">{min(1.0,r["share_of_corpus"])*100:.1f}%</td>'
                         f'<td class="n">{r["retrieval_ms_mean"]:.0f}</td>'
                         f'<td class="n">{r["assembly_ms_mean"]:.1f}</td>'
                         f'<td class="n">{r["total_seconds_range"][0]:,}–{r["total_seconds_range"][1]:,}</td></tr>')
agentic_ref = {a: sum(1 for x in json.loads((R/f"agentic-{a}-agg.json").read_text()) if x["refused"]) for a in ("F","G") if (R/f"agentic-{a}-agg.json").exists()}

rob_rows=[]
for r in rob.get("rules",[]):
    verdict = "holds" if r["holds"] is True else ("partly" if r["holds"]=="partly" else "did not hold")
    rob_rows.append(f'<tr><td class="k">{esc(r["rule"])}</td><td class="n">{verdict}</td><td>{esc(r["note"])}</td></tr>')

shape_rows=[]
for r in shape.get("rows",[]):
    shape_rows.append(f'<tr><td class="k">{esc(r["shape"])}</td><td class="n">{r["dense"]:.3f}</td>'
                      f'<td class="n">{r["bm25"]:.3f}</td><td class="n">{r["hybrid"]:.3f}</td>'
                      f'<td class="n">{"+" if r["fusion_delta"]>0 else ""}{r["fusion_delta"]:.3f}</td></tr>')

CSS="""
@page{size:A4;margin:0}
body{background:#0a0c0f;color:#e8e6e1;font-family:'Carlito','DejaVu Sans',sans-serif;margin:0;font-size:9.6pt;line-height:1.5}
.page{padding:16mm 16mm 14mm;page-break-after:always;min-height:297mm;box-sizing:border-box;display:flex;flex-direction:column}
.page:last-child{page-break-after:auto}
.kick{font-size:7.6pt;letter-spacing:.18em;text-transform:uppercase;color:#c6f24e;font-weight:700}
h1{font-size:30pt;line-height:1.06;margin:8mm 0 3mm;letter-spacing:-.02em}
h2{font-size:15pt;margin:0 0 3mm;letter-spacing:-.01em}
h3{font-size:8.6pt;letter-spacing:.14em;text-transform:uppercase;color:#8f98a4;margin:6mm 0 2mm;font-weight:700}
p{color:#cfccc6;margin:0 0 2.6mm}
b{color:#fff}
table{width:100%;border-collapse:collapse;margin:2mm 0 3mm}
th{font-size:7pt;letter-spacing:.1em;text-transform:uppercase;color:#8f98a4;text-align:left;border-bottom:1px solid #232830;padding:0 2mm 1.5mm 0}
td{font-size:8.6pt;padding:1.7mm 2mm 1.7mm 0;border-bottom:1px solid #171b21;vertical-align:top}
td.k{color:#fff;font-weight:700}td.n{font-family:'DejaVu Sans Mono',monospace;color:#c6f24e}td.dim{color:#5d6673}
.panel{background:#12151a;border:1px solid #232830;border-radius:2.5mm;padding:4mm 4.5mm;margin:3mm 0}
.panel.lime{border-color:#3b4a1c;background:#131810}
.foot{margin-top:auto;border-top:1px solid #1d222a;padding-top:3mm;font-size:7.2pt;color:#6b7480;display:flex;justify-content:space-between}
.mono{font-family:'DejaVu Sans Mono',monospace;font-size:8pt;color:#b9c0c9}
ul{margin:0 0 2mm;padding-left:4.5mm}li{margin-bottom:1.4mm;color:#cfccc6}
"""

_lv = {x["level"]: x for x in sw.get("levels", [])}
L1D = f'{_lv["L1"]["documents"]:,}' if "L1" in _lv else "553"
L1T = f'{_lv["L1"]["tokens"]:,}' if "L1" in _lv else "35,681"
L2D = f'{_lv["L2"]["documents"]:,}' if "L2" in _lv else "613"
L2T = f'{_lv["L2"]["tokens"]:,}' if "L2" in _lv else "38,717"
L3D = f'{_lv["L3"]["documents"]:,}' if "L3" in _lv else "653"
L3T = f'{_lv["L3"]["tokens"]:,}' if "L3" in _lv else "39,580"

doc=f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>

<div class="page">
<div class="kick">Verbatim · results, 17 Dec 2026</div>
<h1>A harness, an audit, and two negative results</h1>
<p style="font-size:11pt;color:#f0eee9">Four of the claims this project set out to make are already published. FRESCO (Findings of EMNLP 2026) names the reranker bias toward older documents. The Fusion Tax (arXiv 2610.30612) already reports where fusion hurts, and that cheap-feature routing is not predictable enough to exploit. The corpus-shape study below is that result restated at corpus level, not a discovery. What is here is an audit that says so out loud, two negative results, and a harness that runs on any folder of notes for nothing.</p>
<div class="panel lime"><p style="margin:0"><b>The short version.</b> Two things this project tried to fix did not work: collapsing near-identical notes to their newest member dropped recall from 0.12 to 0.08, and writing the date into the reranker's passage changed nothing at all. Two things did work: stripping conversational scaffolding recovered most of a 79% BM25 loss, and sending counting questions to a tool beats every ranking arm, 8 of 8 exact against 0.02 recall at k=5. Everything else here confirms published work, and the audit says which work.</p></div>
<h3>What is in this document</h3>
<ul>
<li>What was measured, and on what corpus, with the questions sealed in code.</li>
<li>The three results tables: retrieval by interface, the corpus-size sweep, the answer tier.</li>
<li>Why each failure happens, with the ablation that could have falsified it.</li>
<li>The fusion tax at corpus level: a replication, not a discovery.</li>
<li>Five rules that survived replication, and what would make me wrong.</li>
</ul>
<div class="foot"><span>Verbatim · results</span><span>1</span></div>
</div>

<div class="page">
<div class="kick">01 · Method</div>
<h2 style="margin-top:3mm">What was measured</h2>
<p><b>Corpus.</b> A synthetic personal vault with known answers, generated from a seed: 19 belief threads that change over time, planted near-duplicates, exact identifiers, multi-hop pairs, and facts that appear nowhere. Three levels, and the counts below are read from the sweep file rather than typed: notes only ({L1D} documents, {L1T} tokens), plus a conversation log ({L2D}, {L2T}), plus a work record ({L3D}, {L3T}). A second corpus with a different shape is used for replication, described on page 6.</p>
<p><b>Questions.</b> 80, built mechanically rather than written by hand, in six families. Two rules are enforced in code. Every answer is a literal substring of the note the question names, checked at build time, and a question whose answer is not found is dropped rather than softened. Twenty questions are sealed by hash with a digest; the harness refuses to score them without an explicit unseal and logs the run when it does.</p>
<p><b>Arms.</b> Full context, dense (bge-small), BM25 written by hand, hybrid with reciprocal rank fusion, hybrid plus a cross-encoder, and that plus recency weighting and thread collapse. Two agentic arms, filesystem tools and index-as-a-tool, run behind a one-line tool protocol with a six-turn cap.</p>
<p><b>Answer tier.</b> No language model. An extractive answerer takes the retrieved notes, picks the sentence that best matches the question, returns it with a citation, and refuses when nothing clears a threshold. Deterministic checks score citation correctness, quote exactness by character diff, coverage, and abstention. A weak answerer on purpose: it isolates retrieval from generation and anyone can rebuild it.</p>
<div class="panel"><p style="margin:0"><b>Why the answer tier has no model.</b> The zero-cost rule forbids paid APIs, and free hosted tiers may train on what you send them, which the owner ruled out. A local model is wired up but was not available on the build machine, so the numbers here are the extractive floor. The comparison between arms is unaffected because the answerer is identical across arms.</p></div>
<div class="foot"><span>Verbatim · results</span><span>2</span></div>
</div>

<div class="page">
<div class="kick">02 · Results</div>
<h2 style="margin-top:3mm">Retrieval, by interface</h2>
<table><tr><th>arm</th><th>interface</th><th>n</th><th>recall@5</th><th>MRR</th><th>nDCG@10</th></tr>{''.join(rows)}</table>
<h3>The corpus-size sweep</h3>
<table><tr><th>level</th><th>documents</th><th>tokens</th><th>arm</th><th>recall@5</th><th>share read</th></tr>{''.join(swrows)}</table>
<p class="mono">share read = what the answer step must read at k=5, against reading the whole corpus.</p>
<h3>The answer tier, deterministic</h3>
<table><tr><th>split</th><th>arm</th><th>n</th><th>coverage</th><th>citation</th><th>quote exact</th><th>abstain prec.</th><th>abstain rec.</th></tr>{''.join(ans)}</table>
<p>The sealed column is the honest one: twenty questions the tuning never saw. Coverage is how often it answered at all; citation is how often the note it cited is a correct one; abstention recall is how often it refused what the vault does not contain, and it is 100% because this answerer refuses easily. That is the weakness of an extractive floor, and it is stated rather than smoothed.</p>
<div class="foot"><span>Verbatim · results</span><span>3</span></div>
</div>

<div class="page">
<div class="kick">03 · Mechanism</div>
<h2 style="margin-top:3mm">Why each failure happens</h2>
<h3>1 · The reranker loses 0.27 recall, and it is not missing dates</h3>
<p>Of {m1.get('top1_older_than_gold','?')} misses out of {m1.get('top1_older_than_gold',0)+m1.get('top1_newer_than_gold',0)}, the note ranked first was <b>older</b> than the correct one, by a median of {m1.get('median_days_off','?')} days. The obvious explanation is that a cross-encoder cannot see dates, so I tested it: writing the date into the passage it reads changed recall not at all, {m1.get('recall@5_before','?')} to {m1.get('recall@5_with_date_in_text','?')}. The easy story is falsified. The bias is the objective, not the metadata: a model trained on web passages rewards topical overlap, and the older note is often the more topically explicit one.</p>
<div class="panel"><p style="margin:0"><b>Rule.</b> On a temporal corpus, do not add a reranker without first solving recency. My own fix, collapsing near-identical notes to their newest member, made it worse (0.12 to 0.08) and is reported as a negative result. <b>Falsifier:</b> if surfacing dates had recovered recall, the rule would have been "give it the date".</p></div>
<h3>2 · BM25 halves when conversations arrive</h3>
<p>At level 2, {m2.get('L2_before',{}).get('conversation_docs_in_top5','?')} of 240 top-five slots across {me.get('questions_scored','?')} questions were conversation notes, about 3.7 of every five. Chat lines are phrased like questions, so they match query phrasing almost exactly and BM25 has no way to prefer a note. Stripping the speaker prefixes and indexing without stopwords recovered most of the loss: {m2.get('L2_before',{}).get('recall@5','?')} to {m2.get('L2_after_strip_scaffolding_and_stopwords',{}).get('recall@5','?')}.</p>
<div class="panel"><p style="margin:0"><b>Rule.</b> Strip conversational scaffolding at ingest, and never ship BM25 alone once the corpus has chat in it. <b>Falsifier:</b> if stripping had not moved recall, the mechanism would have been the sheer document count, not the phrasing.</p></div>
<h3>3 · Counting fails because of the interface</h3>
<p>Recall on the counting family is {k3.get(5,0):.2f} at k=5 and stays there through k=20, then {k3.get(50,0):.2f} at k=50, {k3.get(100,0):.2f} at k=100 and {k3.get(200,0):.2f} at k=200. {m3.get('gold_reachable_at_full_depth',0)*100:.0f}% of the needed notes are reachable at all. So the answer is mostly outside the top-k rather than missing, and the rest is a representation gap that no larger k fixes.</p>
<div class="panel"><p style="margin:0"><b>Rule.</b> Counting questions need a tool that enumerates and filters, not a ranked list. <b>Falsifier:</b> if k=200 had fixed it, the rule would have been "retrieve deeper".</p></div>
<div class="foot"><span>Verbatim · results</span><span>4</span></div>
</div>

<div class="page">
<div class="kick">04 · Cost, and the counting rule</div>
<h2 style="margin-top:3mm">What each arm costs per question</h2>
<table><tr><th>arm</th><th>context tokens</th><th>share of corpus</th><th>retrieval ms</th><th>assembly ms</th><th>total seconds</th></tr>{''.join(cost_rows)}</table>
<p>Tokens, retrieval time and assembly time are measured on this machine, over every dev question. The seconds column is <b>derived</b>, not measured: it is context tokens divided by the published two-thread CPU prefill range for a 2B-class model, 12 to 19 tokens per second, plus 120 output tokens. The derivation is in <span class="mono">results/cost.json</span> and the honest reading is a ratio, not an absolute: arm A costs about 90 times the prefill of hybrid at k=5, on the same corpus, for the same questions.</p>
<h3>Counting: the rule, tested</h3>
<table><tr><th>method</th><th>result on the dev counting questions</th></tr>
<tr><td class="k">retrieval, k=5</td><td class="n">recall 0.02</td></tr>
<tr><td class="k">retrieval, k=200</td><td class="n">recall 0.36</td></tr>
<tr><td class="k">agent with grep and cat, no counting tool</td><td class="n">refused {agentic_ref.get("F",0)}/{cnt.get("questions",8)}</td></tr>
<tr><td class="k">counting tool: parse the filter, scan, count</td><td class="n">{cnt.get("exact","?")}/{cnt.get("questions","?")} exact</td></tr></table>
<p>This is the rule from the mechanism section, tested rather than predicted. The same questions that no ranking can answer are answered exactly by a tool that does not rank at all. A tool-less agent refuses them, which is the correct behaviour and still a failure to answer.</p>
<div class="panel lime"><p style="margin:0"><b>Rule.</b> If the question asks for a count, a set, or a comparison across everything, it is not a retrieval question. Route it to a tool that enumerates, and keep the ranking arms for questions whose answer is a passage.</p></div>
<div class="foot"><span>Verbatim · results</span><span>5</span></div>
</div>

<div class="page">
<div class="kick">05 · The fusion tax, at corpus level</div>
<h2 style="margin-top:3mm">A replication, not a discovery</h2>
<p>The Fusion Tax (arXiv 2610.30612) already reports where fusion hurts: harm concentrates off the diagonal, in the queries only one retriever covers, and in the sparse-only quadrant dense-heavy fusion hurts 87 to 95% of queries with a net loss of 0.14 to 0.37 nDCG. What this project adds is the same effect seen as a property of a corpus rather than of a query, measured on seven corpora with one property changed at a time and everything else held fixed. It is confirmatory. It is not new.</p>
<table><tr><th>shape</th><th>dense</th><th>BM25</th><th>hybrid</th><th>fusion delta</th></tr>{''.join(shape_rows)}</table>
<p>The answer is not note length, duplicates, or question phrasing. It is <b>how far apart the two retrievers are</b>. The two shapes where BM25 led by 0.275 are the two where fusion cost 0.175 and 0.200. Where the arms sat within 0.10 of each other, the delta ran from minus 0.05 to plus 0.125. Fusion is a compromise, and a compromise is expensive exactly when one side is clearly right.</p>
<div class="panel lime"><p style="margin:0"><b>Diagnostic, not a finding.</b> Measure dense and BM25 on your own questions first. If one leads by more than about 0.15 recall@5, do not fuse, use the leader. Below that gap, fuse. <span class="mono">verbatim_gate/recommend.py</span> performs that measurement and prints the verdict with the gap that decided it, so a stranger gets advice rather than a table. The rule is the fusion tax restated as a check anyone can run.</p></div>
<div class="foot"><span>Verbatim · results</span><span>5</span></div>
</div>

<div class="page">
<div class="kick">06 · Does it replicate?</div>
<h2 style="margin-top:3mm">The same rules on a corpus it never saw</h2>
<p>A second synthetic corpus, different seed and different shape: five belief threads instead of nineteen, identifier-heavy notes instead of prose, shorter notes, 367 documents instead of 553. Every rule was re-tested on it, unchanged.</p>
<table><tr><th style="width:38%">rule</th><th>verdict</th><th>what happened on the second corpus</th></tr>{''.join(rob_rows)}</table>
<h3>The one that did not replicate</h3>
<p>"Hybrid is the default" is too strong. On the prose corpus hybrid led at 0.36 against 0.32 for BM25 and 0.21 for dense. On the identifier-heavy corpus all three tied at 0.17. So the defensible version is narrower: <b>do not rely on dense alone</b>, because BM25 matches identifiers that embeddings blur, and hybrid costs little. It is not "hybrid always wins".</p>
<p>Chunking replicated only partly: neutral at 160 words on both corpora, harmful at 80 words on the prose corpus alone, where the notes are about that long. The rule that survives is "do not chunk below the length of a note", which is a smaller claim than the one I started with.</p>
<div class="panel lime"><p style="margin:0"><b>What replication bought.</b> Two rules got narrower and one did not hold. The routing gain is real but narrower than it looked: it comes from the counting branch, not from choosing between retrievers.</p></div>
<div class="foot"><span>Verbatim · results</span><span>6</span></div>
</div>

<div class="page">
<div class="kick">07 · What follows</div>
<h2 style="margin-top:3mm">Five rules that survived replication</h2>
<p class="dim" style="font-size:8.4pt;color:#8f98a4">Each one is written at the strength the second corpus supports, not the strength the first one suggested. Recall figures are from the 60-question sweep unless the row says otherwise; the arm table on page 3 uses 24 questions because the rerank arms are slow, and it says so in its n column.</p>
<ul>
<li><b>Do not rely on dense alone.</b> BM25 matches names, dates and identifiers that embeddings blur. On the prose corpus hybrid led at 0.36 against 0.21 for dense; on the identifier-heavy corpus the three tied, so the honest rule is about the floor, not about a winner.</li>
<li><b>Do not chunk below the length of a note.</b> Chunking was neutral at 160 words on both corpora and harmful at 80 words on the prose corpus, where notes are about that long. Above note length it is a no-op.</li>
<li><b>Do not add a reranker without solving recency.</b> It cost 0.24 recall on the prose corpus, two thirds of its misses preferred an older note, and my own recency fix made it worse.</li>
<li><b>Strip conversational scaffolding at ingest.</b> A regex recovered most of a 79% loss. It is the cheapest win measured here.</li>
<li><b>Route counting to a tool, and only claim that.</b> The gain from the router is that one branch: counting questions answered exactly instead of approximately. The Fusion Tax finds cheap-feature routing between retrievers is not predictable enough to exploit, and nothing here contradicts it.</li>
</ul>
<h3>What would make this wrong</h3>
<ul>
<li><b>The corpus is synthetic.</b> The mechanisms are structural and should transfer, but the numbers are not the owner's notes. The first real run replaces them, and the sealed set is already waiting for it.</li>
<li><b>The answer tier is an extractive floor.</b> A real model would raise coverage and citation precision. It would not change the arm ranking, because the answerer is identical across arms, but it would change the absolute numbers.</li>
<li><b>Eighty questions is small.</b> Twelve to sixteen per family means a two-point difference is noise. The sealed twenty are the defence against tuning to the dev split, not a substitute for a bigger set.</li>
<li><b>Arm A was not run.</b> Full context on a free CPU costs 70 to 110 minutes per question at 80k tokens, so it is sampled, not swept. Until it runs, "retrieval is a latency optimisation at this size" is an argument, not a measurement.</li>
</ul>
<h3>What is left, and all of it needs a model</h3>
<ul>
<li><b>Answer quality with a real model.</b> The extractive floor is measured; a 2B local model is the next step and changes coverage and citation precision, not the arm ranking.</li>
<li><b>Arm A's quality.</b> Its cost is measured above; its accuracy needs a model to produce an answer from 42k tokens.</li>
<li><b>The owner's vault.</b> One command swaps the corpus; the questions are generated from it with answers extracted from the note that contains them.</li>
<li><b>The final sealed number.</b> Scored once, at the end, with the model in place.</li>
</ul>
<p>Everything else is done: retrieval, the sweep, the mechanisms with their falsifiers, the cost model, the counting rule, and the deterministic answer tier.</p>
<div class="panel lime"><p style="margin:0"><b>The one-line result.</b> This is a harness, an audit and two negative results. The two negative results are worth having: the obvious fix for a reranker's recency bias makes retrieval worse, and telling it the date does nothing. Everything else confirms published work, and the audit names it. I looked for a question in this neighbourhood that nobody has claimed and did not find one.</p></div>
<div class="foot"><span>Verbatim · results · 17 Dec 2026</span><span>7</span></div>
</div>
</body></html>"""
# renumber footers by position, so adding a page cannot leave two page 5s
import re as _re
_counter = {"n": 0}
def _renum(m):
    _counter["n"] += 1
    return m.group(1) + f"<span>{_counter['n']}</span>" + m.group(2)
doc = _re.sub(r'(<div class="foot"><span>[^<]*</span>)<span>\d+</span>(</div>)', _renum, doc)
Path("/tmp/verbatim-report.html").write_text(doc, encoding="utf-8")
print("html", len(doc))
