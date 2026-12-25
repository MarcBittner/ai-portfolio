# Product security advisory desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://psirt-advisory-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An outside researcher reports a bug in a streaming data platform. This page scores the report,
names the team that should fix it, suggests a fix for the whole kind of bug, and drafts the public
warning, called an advisory.

**Live demo: [psirt-advisory-desk.demo.tanglement.ai](https://psirt-advisory-desk.demo.tanglement.ai)**

All reports and names are invented, and publishing is simulated.

![A triaged report with its score, owner and reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/psirt-advisory-desk/docs/main.webp)

## Try it

1. The page opens on **VR-101**, an overflow in the broker. You see a score of 9.8, the fix owner, a quoted sentence and a starting fuzz test.
2. Press **Draft with model**. An advisory appears with the gate result. This can take half a minute.
3. Press **Check publish gate**: it is blocked. Type 24.2.7 in **Fixed in version**, tick the two boxes and check again. It reads ready to publish.
4. Open **VR-107**, a duplicate, and **VR-108**, a payment demand that is asked for details.
5. Press **Triage it** to score the sample pasted report, then **Run against labelled reports**.

## What it does

| Part | What it does |
|---|---|
| Disclosure inbox | Eight invented reports with severity and status |
| Triage | Class, component and owner, and where they apply a score, dates and quotes |
| Kill the whole class, not one bug | A shared fix, a check for the build, and a fuzz starting file for triaged memory and sandbox bugs |
| Advisory | A draft and the publish gate |
| Paste a report | Triages your own text |
| Does the triage hold up? | Compares the rules with the labels on the eight reports |

## How the AI is kept honest

- **Code triages, the model writes the Impact text.** It writes it from the bug class, component and a stock sentence. It is not given the report.
- **The paragraph is filtered.** It is rejected for digits, the text CVE- or CWE-, some claims about exploitation or fixes, some exploit words, or over 600 characters. "It was never exploited" passes.
- **The publish gate takes your word.** It wants a triaged report, a version like 24.2.7, a test tick and, for high or critical, a second reviewer tick. It does not check that these are true.
- **Moved settings are quoted.** Where a sentence moves a default setting, it is quoted. Each bug class also sets fixed impact values.
- **It works without a model.** With no gateway set, or a refused connection, the stock sentence is used.

![The publish gate blocking a draft with no fixed version](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/psirt-advisory-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  R[Invented reports] --> T[Triage rules]
  A --> T
  T --> D[Advisory draft]
  D --> M[Model gateway]
  M --> F[Text filter] --> D
  T --> G[Publish gate]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| API | FastAPI with Pydantic, served by Uvicorn |
| Page | One static HTML file with its own script |
| AI | Optional, over a chat completions gateway |
| Data | Eight invented reports in the code |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn psirt.api:app --port 8080
```

Open http://localhost:8080. Set `LLM_GATEWAY_URL` to a chat completions gateway that needs no key and no model name. Without it, the advisory uses stock text.

## Technical details

- **Score:** CVSS 3.1 base score, computed in `engine.py` and tested against a few vectors.
- **Rules:** class and component come from keyword patterns. A report with no matching component is put on the broker.
- **Duplicates:** the same class and component as a triaged built-in report counts as a duplicate, even if the bug differs.
- **Dates:** a fix is due 7 days after a critical report, 30 after a high one and 90 after a medium one. Disclosure is 90 days.
- **Missing details:** a report with no known bug class, or no steps to reproduce, can be marked as needing information.
- **Privacy:** there is no login. Pasted reports are not saved by the app or sent to the model. A draft request sends the forwarded address, when there is one, to the gateway.
- **Evaluation:** the rules were written alongside the eight reports, so it catches regressions and is not an accuracy measure.
- **Not included:** no mailbox, no CVE requests, no fuzzer run and no publishing.
