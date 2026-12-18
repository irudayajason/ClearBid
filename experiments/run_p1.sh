#!/usr/bin/env bash
# Runs the P1 benchmarks in sequence so GPU experiments never overlap. Usage: bash experiments/run_p1.sh
set -u
cd "$(dirname "$0")/.."
PY=.venv/Scripts/python
[ -x "$PY" ] || PY=.venv/bin/python
export PYTHONIOENCODING=utf-8
stamp() { date -u +%Y%m%dT%H%M%SZ; }

E01=experiments/results/E-01/$(stamp)-all; mkdir -p "$E01"
$PY -c "import sys; sys.path.insert(0,'experiments'); from common import save, environment; from pathlib import Path; save(Path('$E01/env.json'), environment())"
for c in pdfplumber docling-cpu docling-cuda; do
  full=""; [ "$c" != "docling-cpu" ] && full="--full"
  echo "== E-01 $c"; $PY experiments/e01_parser.py --candidate $c --out "$E01" $full || echo "E-01 $c FAILED"
done

E02=experiments/results/E-02/$(stamp)-all; mkdir -p "$E02"
for c in rapidocr docling-rapidocr; do
  echo "== E-02 $c"; $PY experiments/e02_ocr.py --candidate $c --out "$E02" || echo "E-02 $c FAILED"
done

echo "== E-05"; $PY experiments/e05_context_coverage.py || echo "E-05 FAILED"
echo "== E-03"; $PY experiments/e03_models.py --models gemma4:e4b,qwen3.5:9b,granite4.1:8b,phi4-mini || echo "E-03 FAILED"
echo "ALL DONE"
