#!/usr/bin/env bash
# Point Trueline at any folder of notes and get a table. No model, no key, no network.
#
#   ./scripts/point_at.sh ~/some-notes
#
# It ingests the folder, prints the census, builds a question set from the corpus
# itself (answers extracted from the note that contains them), seals twenty, and
# runs the arms plus the chunking and routing study.
set -euo pipefail
cd "$(dirname "$0")/.."
FOLDER="${1:-}"
if [ -z "$FOLDER" ] || [ ! -d "$FOLDER" ]; then
  echo "usage: $0 <folder-of-notes>"; exit 2
fi
NAME="$(basename "$FOLDER" | tr -c 'a-zA-Z0-9' '-')"

echo "== ingest"
python -m src.ingest --vault "$FOLDER" --out "corpus-$NAME" --level L1

echo "== census"
python -m src.census --corpus "corpus-$NAME" --json "results/census-$NAME.json" | head -20

echo "== questions, generated from this corpus"
python -m tools.make_questions --corpus "corpus-$NAME" \
  --out "evals/questions-$NAME.yaml" --sealed-out "evals/sealed-$NAME.json"

echo "== arms, chunking and routing"
python -m src.study --corpus "corpus-$NAME" --questions "evals/questions-$NAME.yaml" --name "$NAME"

echo "== recommendation"
python -m src.recommend --corpus "corpus-$NAME" --questions "evals/questions-$NAME.yaml"

echo "== counting tool"
python -m src.counting --corpus "corpus-$NAME" --questions "evals/questions-$NAME.yaml" | head -6

echo
echo "Done. Nothing left this machine. Results in results/study-$NAME.json"
