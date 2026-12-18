# Trueline. Every target runs offline and costs nothing.
VAULT ?= ../my-vault
CORPUS ?= corpus
ARM ?= C
LEVEL ?= all
QFILE ?= evals/questions.yaml
POLICY ?= llm
HF_REPO ?= ggml-org/gemma-4-E2B-GGUF
QUANT ?= Q4_K_M
MODEL_PATH ?= models/gemma-4-E2B-Q4_K_M.gguf

.PHONY: gate demo help setup model server fixture vault-s ingest census ids questions eval matrix agentic report stub bootstrap clean

gate:
	./trueline gate --folder $(VAULT)

demo:
	python demo/make_demo.py

demo-gate:
	python demo/make_demo.py
	./trueline --state .trueline-demo init --folder demo/corpus-v1 --force
	./trueline --state .trueline-demo gate --folder demo/corpus-v1
	@echo '--- now the corpus that moved: the gate must exit 1 ---'
	./trueline --state .trueline-demo gate --folder demo/corpus-v2 || true

help:
	@echo "make gate VAULT=..    exit 1 when retrieval regressed against the baseline"
	@echo "make demo             build the two demo corpora"
	@echo "make setup            install the retrieval stack (CPU only)"
	@echo "make model            download the local model (~2 GB, public, no key)"
	@echo "make server           serve it on 127.0.0.1:8080 (leave running)"
	@echo "make fixture          build a synthetic vault and corpus, no personal data"
	@echo "make ingest VAULT=..  normalise a vault into $(CORPUS)/documents.jsonl"
	@echo "make census           the numbers: docs, tokens, dates, duplicates"
	@echo "make ids GREP=word    list note ids to cite in questions"
	@echo "make questions        check evals/questions.yaml is complete"
	@echo "make eval ARM=C       retrieval metrics for one arm"
	@echo "make matrix           every arm the machine can run, one table"
	@echo "make vault-s          synthetic vault with known answers (no personal data)"
	@echo "make agentic ARM=G    the model drives retrieval; needs make server or make stub"
	@echo "make stub             a fake model on :8099, so the harness runs with no download"
	@echo "make report           results/report.html, dark, self-contained"
	@echo "make bootstrap        all of the above in one go, from a fresh Codespace"

setup:
	pip install -r requirements.txt

# One public download, no account, no key. ~2 GB, once.
model:
	pip install -q huggingface_hub llama-cpp-python[server]
	huggingface-cli download $(HF_REPO) --include '*$(QUANT)*' --local-dir models

# Serves the local model on an OpenAI-compatible endpoint. Leave it running.
server:
	python -m llama_cpp.server --model $(MODEL_PATH) --port 8080 --n_ctx 8192 --n_threads 2

vault-s:
	python -m tools.make_vault_s --notes 200 --out tests/vault-s

agentic:
	python -m trueline_gate.agentic --corpus $(CORPUS) --questions $(QFILE) --arm $(ARM) --policy $(POLICY)

stub:
	python -m tools.stub_llm --port 8099

report:
	python -m trueline_gate.report

bootstrap:
	./scripts/bootstrap.sh

fixture:
	python -m tools.make_fixture
	python -m trueline_gate.ingest --vault tests/fixture-vault --out tests/fixture-corpus
	python -m trueline_gate.census --corpus tests/fixture-corpus

ingest:
	python -m trueline_gate.ingest --vault $(VAULT) --out $(CORPUS)

census:
	python -m trueline_gate.census --corpus $(CORPUS) --json results/census.json

ids:
	python -m trueline_gate.ids --corpus $(CORPUS) $(if $(GREP),--grep $(GREP),)

questions:
	python -m trueline_gate.check_questions --questions evals/questions.yaml

eval:
	python -m trueline_gate.eval --corpus $(CORPUS) --questions evals/questions.yaml --arm $(ARM)

matrix:
	python -m trueline_gate.matrix --corpus $(CORPUS) --questions evals/questions.yaml

clean:
	rm -rf $(CORPUS) results/cache results/arm-*.json
