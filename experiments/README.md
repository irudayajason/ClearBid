# P1 Feasibility Experiments

Reproducible benchmarks for Document 04 section 5. Reports: [`reports/`](reports). Raw results: `results/<E-id>/<UTC timestamp>/`, each run with `env.json` (hardware, versions) and `config.json`.

## Setup (Windows, Python 3.13)

```bash
uv venv .venv --python 3.13
```

```bash
uv pip install --python .venv/Scripts/python.exe torch torchvision --index-url https://download.pytorch.org/whl/cu128
```

```bash
uv pip install --python .venv/Scripts/python.exe docling==2.145.0 pdfplumber==0.11.10 pypdfium2 rapidocr onnxruntime sentence-transformers rank-bm25 psutil nvidia-ml-py pyyaml jsonschema requests pytest
```

```bash
ollama pull gemma4:e4b && ollama pull qwen3.5:9b && ollama pull granite4.1:8b && ollama pull phi4-mini
```

Source PDFs are not in git. Set `TIP_SOURCES` to the folder that holds them; `eval/manifest.yaml` gives their SHA-256 hashes to confirm you have the same files.

## Run

```bash
bash experiments/run_p1.sh > experiments/results/run_p1.log 2>&1
```

One experiment at a time:

```bash
.venv/Scripts/python experiments/e01_parser.py --candidate docling-cuda --full
```

| Script | Experiment | Needs |
|---|---|---|
| `e01_parser.py`, `e01_analysis.py` | E-01 parser | GPU optional |
| `e02_ocr.py` | E-02 OCR | CPU |
| `e03_models.py` | E-03 models | Ollama running |
| `e05_context_coverage.py` | E-05 part 1 | CPU |
| (none yet) | E-04, E-05 part 2 | Human labels (T-005) |
| (none yet) | E-06, E-07 | T-208, weeks 6-8 (INT-03) |

## Rules followed

Same documents for every candidate; actual hardware and exact versions recorded per run; all configuration saved; raw outputs kept and never edited; failed and partial runs reported (Phi-4 mini, NVML errors, contaminated VRAM readings). Automatic references are named as such and are not called ground truth. No tuning has been done, so there is no tuning/test overlap yet; E-04 must keep labelled test pages out of prompt tuning.

Files containing tender text or model output are git-ignored but kept on disk.
