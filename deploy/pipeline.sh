#!/usr/bin/env bash

# DataOps-пайплайн: extract → schema validation → quality
# Запуск: bash deploy/pipeline.sh  (или make pipeline)
# Ожидает parquet-файлы в data/

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

RAW_DIR="dataops/storage/raw"
SRC="${1:-data/iavd_incidents_raw_target.parquet}"

if [[ ! -f "$SRC" ]]; then
  echo "Нет файла $SRC. Положите parquet в data/ (см. README)." >&2
  exit 1
fi

echo "══ 1/3 Extract: $SRC"
uv run dataops/ingestion/extract.py --source "$SRC" --raw-dir "$RAW_DIR" --verbose

# берём последний созданный батч
BATCH_DIR=$(ls -dt "$RAW_DIR"/*/ | head -1)
echo "══ Батч: $BATCH_DIR"

echo "══ 2/3 Schema validation"
uv run dataops/validation/schema_validation.py \
  --batch-dir "$BATCH_DIR" --reports-dir dataops/storage/validation --verbose

echo "══ 3/3 Data quality"
uv run dataops/quality/data_quality.py \
  --source "$BATCH_DIR/source.parquet" \
  --contract dataops/config/data_quality_contract.json \
  --output-dir dataops/storage/processed --verbose

# Итоговые данные дашбордов: свежий cleaned.parquet кладём в dataops/data/
LATEST=$(ls -t dataops/storage/processed/cleaned.parquet 2>/dev/null | head -1)
if [[ -n "$LATEST" ]]; then
  mkdir -p dataops/data
  cp "$LATEST" dataops/data/iavd_incidents_raw_target.parquet
  echo "dataops/data/iavd_incidents_raw_target.parquet обновлён из $LATEST"
  echo "(мл-дашборд использует data/MODEL_PREDICTIONS_target.parquet — обновите при наличии)"
fi

echo "Артефакты: dataops/data/"