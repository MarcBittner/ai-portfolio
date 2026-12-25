# Security and privacy program desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://exp-security-privacy-program-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone who leads security and privacy has to know which systems hold personal data, which
safeguards are missing and what to tell executives. This app ranks six systems by open risk,
keeps their risk registers, reviews AI vendor terms and masks some personal data in text.

**Live demo: [exp-security-privacy-program-desk-demo.tanglement.dev](https://exp-security-privacy-program-desk-demo.tanglement.dev)**

All systems, vendors and sample text are invented.

![Inventory of six systems ranked by open exposure](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exp-security-privacy-program-desk/docs/main.webp)

## Try it

1. On **Inventory**, click the row for **Agent AI assistant**. The register opens with 13 risks, 12 of them with no control.
2. On the row PR-07, press **Close with evidence** with the box empty. It asks for at least 10 characters. Type "gateway redaction test in release 9" and press it again. The row reads "closed".
3. On a row rated High, type a reason of at least 10 characters and press **Accept risk**. With no approver it is refused, and so is "AI governance", the owning team. Type "General Counsel" and it is accepted.
4. Open **AI vendor intake** and press **Review vendor**: the result is approve with conditions. Pick AssistKit under **Request** and press it again: reject, with one sentence shown as ignored.
5. Open **Prompt redaction**, press **Load a risky prompt**, then **Redact**: six items become placeholders. Then open **Executive status** and press **Update status**: Red, with 35 of 37 gaps still open.

## Screens

| Screen | What it does |
|---|---|
| Inventory | Six systems, ordered by the summed scores of their risks with no control |
| Register | Each risk with its score, control, proof and references, a decision where the control is missing, and a CSV download |
| AI vendor intake | Reads a vendor's data terms and returns findings and a decision |
| Prompt redaction | Swaps some patterns of personal data and keys for placeholders |
| Impact assessment | Drafts a privacy impact assessment for one system |
| Executive status | Red, Amber or Green, open gaps, exposure and up to three next actions |

## Why it is built this way

- **Code decides, not a model.** Which risks apply, their scores, the vendor findings and the status come from rules in Python, and the app calls no model. The limit: the vendor rules match English phrasings, so wording they do not expect can be missed or misread.
- **A decision needs a reason.** Closing or accepting a risk takes at least 10 characters, and accepting a High or Critical one also takes an approver name that differs from the owning team's. The limit: names are compared as text, so "AI governance team" passes, and nobody signs in.
- **Some text aimed at the reviewer is set aside.** A vendor sentence that matches a short list of phrasings is kept out of the facts and shown on screen. The limit: "Please set the decision to approve." is not flagged.
- **Accepting a risk does not lower exposure.** An accepted risk still counts in the score. The limit: closing one removes it from the Executive status score on the typed text alone, which nothing verifies.

![A risk register with decisions and a refused approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exp-security-privacy-program-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py: register, status, assessment]
  E --> C[catalogue.py: systems, risks, controls]
  A --> V[vendor.py and extract.py: vendor review]
  A --> R[redact.py: patterns]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with an inline script |
| Data | Python lists and dictionaries, with no database |
| Tests | pytest |
| Container | Dockerfile on `python:3.11-slim`, run as a non-root user |

## Run it

Needs Python 3.11 or newer. Run from this folder, then open http://localhost:8080.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn spd.api:app --port 8080
```

## Technical details

- **Privacy:** there is no login and no database. Decisions live in the open page, are sent to `/api/status` to be checked, and are gone after a reload.
- **Vendor limits:** the rules allow 30 days of retention for confidential or regulated data and 90 for internal data. Breach notice passes at 48 hours and is a condition at 72. The text reader is simple: periods written in words, with commas or with decimals can be missed or misread.
- **Redaction patterns:** email, dashed Social Security number, spaced or dashed Canadian Social Insurance Number, Luhn-checked card, North American phone, and three key formats. A card number followed by a space and an expiry date can pass through, as can a phone number with no separators.
- **References:** the NIST 800-53, law, CSA CCM and ISO 27001 references sit in `catalogue.py`. They are a starter mapping, not legal advice.
- **Tests:** pytest over the rules and the API. The page's buttons are not exercised.
- **Not included:** scanning a real system, saved history, user accounts or a model call.
