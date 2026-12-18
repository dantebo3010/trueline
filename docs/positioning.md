# Where this stands

One page, written after checking the tools this would sit next to, from their docs rather than their launch posts. The date is December 2026.

## What already exists

The offline, keyless, CI regression gate is not a new idea. At least six projects shipped it in 2026, and two of them are better at parts of it than this one:

| Tool | Corpus-derived questions with extracted answers | CI gate against a stored baseline | Names the cause, prescribes a fix | No key, no network |
|---|---|---|---|---|
| Ragas | no: synthesises with an LLM | no stored-baseline gate in the OSS package | no | no |
| promptfoo | no: synthesises from prompts | thresholds per assertion, no baseline diff | no | only with a local provider |
| DeepEval | no: synthesiser writes the answers | pytest-style, comparison in the paid platform | no | no |
| Braintrust | no | experiments, comparison in the app | no | no |
| TruLens | no | no | no | no |
| Arize Phoenix | no | experiment comparison, no exit-code gate | no | local OSS, judge needs a model |
| LangSmith | no | offline eval, compare experiments | no | no |
| rag-ci | partly: ground truth anchored to passages, generation needs an API key | yes, with a paired bootstrap interval | no | gate yes, generation no |
| rag-eval | no, you bring the golden set | yes, exit 1 | separates retrieval from generation | yes |
| rag-eval-harness | no | yes, exit 1 | yes-ish: LLM agents explain the failure | gate yes, explanation no |
| toolkit-rag | no, qrels in | yes, with significance and a GitHub Action | no: which queries, not why | yes |
| onus | no | yes, floor and drop gates | partly: `onus explain` on one item | yes |
| raggate | no | yes | no | yes |
| **verbatim** | **yes: by rule, answers taken from the notes, no model** | **yes, exit 1** | **yes: mechanism, basis, fix** | **yes** |

## What this does that those do not

Two things, and neither is a moat:

1. **A prescription with a stated basis.** Every rule prints whether it is `measured` (with the ablation and the number in this repo), `hypothesis` (plausible, untested), or `protocol` (the corpus moved, which is not a retrieval claim). When no rule fires it prints `cause unclear` and the checks it ran. I could not find a tool that does this: the ones that explain use an LLM to do it, which cannot tell you what the explanation is worth.
2. **A question set built without a model.** Every other generator synthesises questions and answers with an LLM, which needs a key, costs money, and produces a question whose answer the same model wrote. Here the answer is taken verbatim from the note before the question exists, so the whole loop runs offline and the same folder always produces the same questions.

## What it will never catch

- **A dense-only regression.** The default gate is lexical. It catches an embedding-model swap by fingerprint, but not a model that is quietly different under the same name, and not a dense arm degrading for its own reasons. That needs `--full` and a model.
- **Answer quality.** No model runs, so nothing here judges whether an answer reads well. It judges whether the note that answers a question still reaches the top of the list, and whether a count is still a count.
- **A corpus that is wrong.** If the note itself is wrong, the gate is happy. It tests retrieval against the record, not the record against the world.
- **Scale.** 28 questions on 61 notes is a smoke test sized to run on every push. It is not a benchmark, and a two-point move on 23 dev questions is noise. At 10,000 documents the gate still runs in 7 seconds, but BM25 itself only scores 0.29 recall@5 there, so a regression has nowhere to fall from and the gate says so.
- **False alarms.** On the ten-case precision bench it caught every degradation that changed retrieval and raised no false alarm on the five clean moves. One injected change had no effect at that corpus size and is reported as such rather than counted as a catch.

## Who should use it

Someone with a folder of notes or documents and a search box over it, who has already been surprised by a bad answer after an import. Not a team with a hosted eval platform and a golden set: they have this covered.
