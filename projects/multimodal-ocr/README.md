# multimodal-ocr

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

![multimodal-ocr](docs/screenshot.png)

An OCR to PII-detection to box-level redaction pipeline that blacks out sensitive text on the page, not just in a string.

**Live:** https://multimodal-ocr-3pfq.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and pick a sample document.
2. See detected spans mapped to token boxes.
3. Compare masked text with the redacted rectangles.

## Architecture

- PII is detected on reconstructed text and redacted on layout.
- Each span maps back to the OCR tokens and bounding boxes it covers.
- Bundled samples run with no model or binary; Tesseract is opt-in.
- **Python 3.11 + FastAPI**, static UI.

## Run locally

```bash
cd projects/multimodal-ocr
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8008
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
