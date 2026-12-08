# pii-redactor

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

![pii-redactor](docs/screenshot.png)

Detect and redact PII in text with a deterministic regex and checksum core, plus an optional LLM entity pass for names, organizations and locations.

**Live:** https://pii-redactor-zuge.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and paste some text.
2. Pick a redaction style and read the spans.
3. Toggle the LLM pass to add names and locations.

## Architecture

- Structured types by regex; cards, IBANs and IPs confirmed by checksum or range.
- Five redaction styles with stable per-value replacement.
- LLM entity pass merges with regex spans and degrades to regex-only.
- **Python 3.11 + FastAPI**; measured precision/recall benchmark.

## Run locally

```bash
cd projects/pii-redactor
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8001
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).


## Benchmark

Measured offline on a synthetic labelled set (`bench/dataset.jsonl`, 190 records, 338 gold entity spans; 20 records are PII-free hard negatives such as order numbers, version strings and checksum-failing digit runs). Every value is fabricated; the set is regenerated deterministically by `bench/make_dataset.py`. A prediction counts only on an exact `(type, start, end)` match. These numbers are for the regex + checksum path only; the dataset deliberately includes international phone formats and non-US street formats the regexes do not cover, which is where the recall misses come from.

Reproduce: `PYTHONPATH=src python bench/bench.py`

<!-- bench:start -->
| Entity type | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| EMAIL | 48 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| IBAN | 44 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| SSN | 47 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| CREDIT_CARD | 44 | 1 | 0 | 0.978 | 1.000 | 0.989 |
| PHONE | 46 | 0 | 12 | 1.000 | 0.793 | 0.885 |
| IP_ADDRESS | 44 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| STREET_ADDRESS | 43 | 0 | 10 | 1.000 | 0.811 | 0.896 |
| **micro-avg** | 316 | 1 | 22 | 0.997 | 0.935 | 0.965 |
<!-- bench:end -->

`--live` runs the same harness with the LLM NER pass merged in. No live numbers are published here because none were measured; `tests/test_bench.py` fails if the table above drifts from the script's output.

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
