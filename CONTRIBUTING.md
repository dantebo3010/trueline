# Contributing

Small repo, one rule that matters: **every claim in the README is a number from a run on
the machine described in `docs/benchmarks.md`.** If you change behaviour, re-measure the
numbers your change touches, or say in the pull request which claim is now stale. A change
that makes the tool more sophisticated without making it catch more real regressions is
not an improvement, and the project would rather hear that than have it shipped.

## Getting set up

```bash
git clone https://github.com/phanindrasai27/verbatim && cd verbatim
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"     # numpy, fastembed, pypdf: what the benchmarks used
make demo-gate              # the whole demo, three gates, no network
python -m unittest discover -s tests -p "test_*.py"
```

The fast path has no dependencies at all: `pip install .` and `make demo-gate` work on a
bare interpreter. numpy, fastembed and pypdf are optional and only widen what runs.

## What a pull request needs

- Tests pass, including on the oldest supported interpreter (3.10) and the newest (3.13).
  CI runs the matrix; do not merge red.
- A behaviour change comes with a test that would fail without it. The two bugs this repo
  found in its own history were both caught by an assertion that had been written for a
  different reason.
- If the change affects a number in the README, `docs/benchmarks.md` or
  `fixtures/expected.json`, update it in the same commit and say what moved.
- No network in tests, no keys, no sleeps longer than a second.

## Where things are

| path | what lives there |
|---|---|
| `verbatim_gate/regress.py` | the four verbs, the gate's decision, the diagnosis |
| `verbatim_gate/qgen.py` | question generation by rule, the sealed split, the family caps |
| `verbatim_gate/bm25.py` | lexical scoring: pure Python, plus a numpy path that must agree with it |
| `verbatim_gate/dense.py` | the optional embedding arms and the content-hash cache |
| `verbatim_gate/extract.py` | what each file format turns into |
| `tools/make_wide.py`, `tools/show_gap.py` | the large synthetic corpus and the paired-test demonstration |
| `docs/benchmarks.md` | where the time goes, measured |

## Style

Match the file you are in. Comments explain *why*, especially where a number or a
threshold was chosen, and name the measurement behind it. No dependency is added to the
fast path: if it needs one, it goes behind an extra and the pure path stays.
