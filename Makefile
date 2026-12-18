# Trueline: the four verbs, the demo, and the checks a contributor runs.
# Everything here works on a bare Python 3.10+ with no dependencies.

FOLDER ?= demo/corpus-v1
MOVED  ?= demo/corpus-v2
STATE  ?= .trueline-demo

.PHONY: help demo demo-gate gate test acceptance fixtures example clean

help:
	@echo "make demo-gate   build two corpora and gate both: the first passes, the second must fail"
	@echo "make demo        build the two demo corpora"
	@echo "make gate        gate $(FOLDER) against the baseline in $(STATE)"
	@echo "make test        the test suite"
	@echo "make acceptance  run the README's commands in a fresh virtualenv"
	@echo "make fixtures    regenerate the format, quote and wide fixtures"
	@echo "make example     regenerate examples/team-notes"
	@echo "make clean       remove generated state and corpora"

demo:
	python demo/make_demo.py

demo-gate: demo
	./trueline --state $(STATE) init --folder $(FOLDER) --force
	./trueline --state $(STATE) gate --folder $(FOLDER)
	@echo "--- now the corpus that moved: the gate must exit 1 ---"
	@if ./trueline --state $(STATE) gate --folder $(MOVED); then \
		echo "the gate passed a corpus that regressed"; exit 1; \
	else \
		echo "the gate failed the corpus that moved, as it must"; \
	fi

gate:
	./trueline --state $(STATE) gate --folder $(FOLDER)

test:
	python -m unittest discover -s tests -p "test_*.py"

# The README executed as a stranger would: every fenced block, in a fresh virtualenv.
acceptance:
	python -m tools.acceptance

fixtures:
	python -m tools.make_formats
	python -m tools.make_wide --notes 4000 --out /tmp/trueline-wide/notes

example:
	python -m tools.make_example

clean:
	rm -rf .trueline-demo demo/corpus-v1 demo/corpus-v2 results/cache
