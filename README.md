# verbatim

A regression test for retrieval.

Your search works today. Then someone imports a folder twice, adds a meeting-notes dump, or re-chunks the index, and it stops working without telling anyone. No error, no failing test, just worse answers. This is the test that catches it, and names what broke.

Four verbs. No API key, no model, no network, no dependencies. It runs on a free CI runner in under a second on a corpus of 110 notes.

## What it catches

Real output from this repo. `demo/make_demo.py` builds two corpora: 61 dated notes, then the same journal six weeks later, after an import added 50 documents and deleted one.

```console
$ python demo/make_demo.py
corpus-v1: 61 notes
corpus-v2: 110 documents, 30 restatements of 5 notes, 20 meeting notes, 1 removed

$ verbatim init --folder demo/corpus-v1
verbatim init  demo/corpus-v1
  61 documents, 28 questions (23 dev, 5 sealed, split 0445ff53264b)
  arm C  recall@5 1.00   12/12 pass
  arm A  recall@5 0.08   1/12 pass
  baseline stored in demo/.verbatim/baseline.json, digest 61b4aec97a42

  next: commit the baseline, then run `verbatim gate` in CI

$ verbatim gate --folder demo/corpus-v1
verbatim gate  demo/corpus-v1
  baseline 2026-12-17T15:09  61 docs  digest 61b4aec97a42
  now      61 docs  digest 61b4aec97a42  (+0, -0)

  arm C  bm25           recall@5 1.00 -> 1.00   +0.00   ok

  no regression: every dev question that passed still passes

$ verbatim gate --folder demo/corpus-v2
verbatim gate  demo/corpus-v2
  baseline 2026-12-17T15:09  61 docs  digest 61b4aec97a42
  now      110 docs  digest c21d92dc7c2e  (+50, -1)

  arm C  bm25           recall@5 1.00 -> 0.75   -0.25   FAIL

  7 of 23 dev questions regressed, 3 causes:
     1  near-duplicate dilution    6 documents added since the baseline sit above the gold note and share 58%, 58%, 58% of their words with it
     2  term flood                 6 added notes contain 75%, 75%, 75% of the question's words and answer none of it; the gold note is now at rank 8
     4  answer drift               the baseline recorded 3, the corpus now says 9 (6 notes added since then mention it)

  first failure:
    q-lexical-009  What did I write about wants and legal?
    6 documents added since the baseline sit above the gold note and share 58%, 58%, 58% of their words with it
    fix: dedupe on ingest, keeping the newest copy of a near-identical note
    basis: measured (docs/writeup.md, the thread-collapse negative result)

  exit 1: retrieval regressed against the stored baseline. `verbatim explain <id>` for one question.
```

When it goes red, one question taken apart:

```console
$ verbatim explain q-lexical-009 --folder demo/corpus-v2
verbatim explain  q-lexical-009
  question  What did I write about wants and legal?
  answer    Log retention is 30 days, and legal wants 90.
  gold      d47be4111b3  'Log retention notes' (2024-02-27)
  baseline  pass  rank 1
  now       rank 7

  cause     near-duplicate dilution
  6 documents added since the baseline sit above the gold note and share 58%, 58%, 58% of their words with it
  fix       dedupe on ingest, keeping the newest copy of a near-identical note
  basis     measured: the ranking-time version of this fix was tried and failed: collapsing near-identical threads after ranking did not recover recall, so the fix has to happen before indexing
  source    docs/writeup.md, the thread-collapse negative result

  ranked above the gold note:
    new  2026-12-19  Log retention notes
    new  2026-12-20  Log retention notes
    new  2026-12-21  Log retention notes
    new  2026-12-22  Log retention notes
    new  2026-12-23  Log retention notes
```

The gate exits non-zero, so the pull request goes red. It does not say "recall dropped": it says which mechanism did it, what that mechanism is based on, and what to do about it.

## Install

```bash
pip install verbatim-gate          # once published; from a clone: pip install .
verbatim --help
```

No key, no model, no network, no dependencies. Python 3.9 and up.

One command from a clone builds both corpora and gates them: the one the baseline
was built from passes, the one that moved fails with its causes named.

```console
$ make demo-gate
```

Or by hand:

```bash
python demo/make_demo.py
verbatim --state demo/.verbatim init --folder demo/corpus-v1
verbatim --state demo/.verbatim gate --folder demo/corpus-v2   # exits 1
```

## The four verbs

| Verb | What it does |
|---|---|
| `init --folder PATH` | Reads the folder, builds the question set from the notes with answers taken from the notes, seals a slice by hash, records a baseline. Writes `.verbatim/`: the corpus snapshot, the questions, the split, the baseline. |
| `run --folder PATH` | Every arm the machine can run, the verdict, and the prescription. `--full` adds the arms that need a local embedding model. |
| `gate --folder PATH` | Compares against the baseline, names the cause of each regression, exits 1 on regression. This is the one that goes in CI. |
| `explain ID` | For one question: which mechanism made it fail, with the numbers, and the fix for that mechanism. |

State lives in `.verbatim/` next to where you run it, never inside the folder being indexed. Pointing this at a vault does not write a byte into that vault.

## A pull request, not a working copy

On a branch the checkout contains the corpus change. If the branch also carries a regenerated baseline, the gate compares the new corpus against itself and passes, which is the tool failing in its primary use case. So the baseline has to come from the branch the change is going into:

```bash
verbatim gate --folder notes --baseline-ref origin/main
```

`tests/test_pr_baseline.py` builds a real repository with a main branch and a pull-request branch that moved the corpus and the baseline together, and asserts both halves: against its own baseline the gate passes, and against `main` it fails. The action passes `origin/<base branch>` automatically on pull requests.

## What it reads

Markdown, plain text, HTML, `.docx` and PDF. HTML and docx are parsed with the standard library; PDF needs one optional dependency:

```bash
pip install "verbatim-gate[docs]"     # pypdf, for PDF only
```

When it is missing, the PDFs are skipped with one line naming the install, not a traceback and not silence. Extraction quality is measured rather than assumed, against `pdftotext` as the reference:

| Document | chars (ours / pdftotext) | word F1 | share of reference words recovered |
|---|---|---|---|
| arXiv paper, 12 pages, two columns | 100,450 / 100,719 | 0.980 | 0.986 |
| a generated report, 8 pages | 15,686 / 15,873 | 0.966 | 0.968 |
| a generated plan, 10 pages | 23,900 / 23,777 | 0.967 | 0.960 |

`python tools/measure_extraction.py file.pdf` reproduces it.

## Does it fire when it should?

The demo shows one bad import, which proves the gate can fire. `tools/precision_bench.py` asks the harder question: ten variants of one corpus, five broken and five merely moved, run blind.

| | result |
|---|---|
| degradations caught | 4 of 4 that changed anything (dilution, term flood, deletion, renames) |
| false alarms on clean moves | 0 of 5 (unrelated notes, harmless appends, same topic with new facts, frontmatter edits, renames no question depends on) |
| injected but with no effect | 1 (ten tag notes that did not displace anything at this size, reported rather than scored) |

One rule was changed because of this bench, not because of the demo: a counting answer that moved because the corpus grew is arithmetic, not a regression. It is reported and the gate does not fail on it. Only a count that falls, or rises by more than the added documents explain, fails.

## How far it scales

`tools/scale_bench.py` builds corpora of 1,000 and 10,000 notes and times all three verbs.

| documents | init | gate | run | gate catches a moved corpus |
|---|---|---|---|---|
| 61 | 0.3 s | 0.2 s | 0.2 s | yes |
| 1,000 | 3.2 s | 0.1 s | 0.1 s | yes |
| 10,000 | 4.5 s | 7.0 s | 1.1 s | no, and the reason matters |

Time is not the limit: 7 seconds at ten thousand documents is fine on a free runner. Statistical power is the limit. At 10,000 notes BM25 itself scores 0.29 recall@5 on that corpus, so most questions already fail at the baseline and a regression has nowhere to fall from. The gate prints that warning itself, because a gate with no headroom is a gate that cannot see anything.

## The prescription is the point

Every eval tool prints a score. A score does not tell you what to change. This does, from the failure itself:

| What the numbers show | What it says |
|---|---|
| counting questions fail while every ranked arm is near zero | no ranked list can count. Route counting to a scan over the corpus. |
| added notes share most of their words with the note that answers the question | dedupe on ingest, keeping the newest copy |
| added notes share the question's words and answer nothing | strip repeated scaffolding before indexing |
| missed notes are more than twice the median length | chunk before indexing |
| the count moved from 3 to 9 | the corpus now says 9. Re-baseline deliberately, or stop importing copies |
| the note is gone | restore it, or retire the question |

Each rule prints its basis, so you can weigh it: `measured` comes with the ablation and the number in this repo, `hypothesis` says the fix is plausible and untested, `protocol` says the corpus moved and that is not a retrieval claim. When no rule fires the tool prints `cause unclear` and the checks it ran, because a guessed fix is worse than an honest unknown.

## What the gate runs, and what it leaves out

The gate runs BM25 and the counting tool. Both are pure Python and deterministic, which is what makes them safe to run on every push in about a second.

It does not run the dense, hybrid or rerank arms: they need a local embedding model, a download, and more time than a free runner should spend. That is a real limitation, and it is why the tool measures retrieval shape rather than answering quality. `run --full` covers them on your own machine.

## In CI: the action

`action.yml` is a composite action. It installs the package from its own checkout, runs the gate, and exposes `verdict` and `exit-code`.

```yaml
- uses: actions/checkout@v4
- uses: actions/setup-python@v5
  with: { python-version: "3.11" }
- uses: your-org/verbatim@v1
  with:
    folder: notes          # what to index
    state: .verbatim       # where the baseline lives, committed
    tolerance: "0.05"      # how much recall may drop before it fails
    fail-on-regression: "true"
```

The baseline is a file, and committing it is what makes the comparison mean anything: `gate` compares the corpus as it is now against the corpus the baseline was built from. The action's body is `scripts/action-gate.sh`, which the repo's tests run directly, so the thing in CI is the thing that was tested.

`verdict` is `pass` or `fail`, and it is written even when the step fails, which GitHub needs if you want to comment on a pull request instead of only blocking it. Set `fail-on-regression: "false"` to read the verdict and decide yourself.

## Two jobs, because the dense arms cost a download

The default gate is BM25 plus the counting tool: pure Python, deterministic, no model, 0.2 seconds. That runs on every push.

An embedding-model swap is caught by fingerprint even then: `init` records the configured backend and model in the baseline, and `gate` fails when they no longer match, with no model loaded. What that cannot see is the model being silently different under the same name, or dense retrieval degrading for a reason of its own.

For that, `--full` adds the dense and hybrid arms, which needs a model:

```bash
pip install "verbatim-gate[dense]"     # fastembed: onnxruntime, no torch, ~130 MB model
verbatim init --folder notes --full    # once, on the model you trust
verbatim gate --folder notes --full    # in the second job
```

Measured here: the dense arms take 1.3 s to index 61 notes and about 2 s for 110, and the model load is 0.6 s. With `fastembed` on a cold runner, the install and the model download are the cost, roughly 30 to 60 seconds, which is why it is a separate job on pull requests rather than a step on every push. The workflow in `.github/workflows/retrieval-gate.yml` has both jobs.

## A second corpus shape

`fixtures/quotes` is 24 short notes about films and books: no identifiers, no numbers, no dates in the prose. The question set that comes out of it is lexical and counting only, which is the point: the tool has to work on a shape it was not designed around. `fixtures/quotes-imported` is the same vault after an import added a tag note and a truncated summary note per source note and renamed one. `fixtures/expected.json` records what the gate should say about each, and `tests/test_regress.py` asserts it.

## How the questions are made

No model writes the questions, because a question whose answer a model also wrote is not a test of retrieval. `verbatim_gate/qgen.py` derives five families from the corpus by rule:

- **identifier**: a reference number in a note, asked by the noun in front of it
- **lexical**: the note's most distinctive sentence, asked as "what did I write about X"
- **recency**: one subject with two different values in the record; the newest note holds the answer
- **counting**: how many notes mention X, answered by scanning, never by ranking
- **absent**: something the corpus never mentions

The sealed slice is chosen by hash and never scored by `gate`, so the number you tune against is not the number you report.

## Where it stands

[docs/positioning.md](docs/positioning.md): what already exists (a lot), what this does that those do not (the prescription layer, and a question set built without a model), and what it will never catch.

## What this is not

It is not a new retrieval method, and it is not a paper. Four of the findings in this project turned out to be already published, and [docs/writeup.md](docs/writeup.md) says which, with citations: the reranker's older-passage bias, the fusion tax, the difficulty of routing between retrievers, and temporal drift in eval sets. What is left is a harness, an audit of what was already known, and two negative results worth keeping. The audit is the useful part for the next person: it saves them the four weeks.

## Limits

- It only catches what the arms it runs can see. The default gate is lexical: a dense-only regression, where the corpus is fine but the embedding model changed under the same name, is caught only by `--full`.
- The question set is generated by rule, so it measures retrieval and counting, not whether an answer reads well.
- 28 questions on 61 notes is a smoke test, not a benchmark. It is sized to run on every push.
- A regression means the corpus moved under a fixed expectation. Sometimes the move is correct: then you re-baseline on purpose, with `init --force`, and the diff is the record of what changed.
- BM25 only in the gate. A dense-only regression, where the corpus is fine but the embedding model changed, needs `run --full` to see.
