# The verdict in a pull request

The terminal output is for the person running it. A pull request needs the verdict where
the reviewer already is: a comment, with the cause and the fix, and a dark page attached as
an artifact for anyone who wants the whole thing.

```yaml
name: retrieval gate
on: pull_request

jobs:
  gate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: write        # the comment below
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0          # the base branch is what the baseline comes from
      - id: gate
        uses: phanindrasai27/verbatim@main
        continue-on-error: true   # so the comment posts even when the gate fails
        with:
          folder: notes
          state: .verbatim
          report: verbatim-gate.md
      - name: Post the verdict
        if: always()
        env:
          GH_TOKEN: ${{ github.token }}
        run: gh pr comment "${{ github.event.pull_request.number }}" --body-file verbatim-gate.md
      - name: Keep the readable page
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: verbatim-report
          path: verbatim-gate.md
      - name: Fail the job if the gate failed
        if: steps.gate.outputs.verdict == 'fail'
        run: exit 1
```

`--report` writes the file from the same run that produced the terminal output, so the
comment, the artifact and the exit code cannot disagree. Two formats, chosen by extension:

- `.md`: a compact comment. The verdict, the corpus delta, a per-arm table, the paired
  test, and up to five broken questions with the cause and the fix.
- `.html`: one self-contained dark page, no scripts and no external assets, for the
  artifact or for attaching to an email.

What the comment looks like when the gate fails:

```markdown
## ❌ verbatim gate: failed

`notes`

Corpus: 61 documents at the baseline, 110 now (+50, -1).

| arm | before | now | change |
|---|---|---|---|
| C bm25 | 1.00 | 0.75 | -0.25 |

Paired test, arm C: 3 broke, 0 recovered of 3 changed questions, p=0.125.

**`q-lexical-009`** What did I write about legal and wants?
- cause: near-duplicate dilution
- fix: dedupe on ingest, keeping the newest copy of a near-identical note
```

The numbers in that block are the demo corpus, not a mock: `make demo-gate` produces
exactly that failure, and `verbatim gate --folder demo/corpus-v2 --report out.md` writes
that file.
