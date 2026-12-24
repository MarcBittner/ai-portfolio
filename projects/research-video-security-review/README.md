# Security design review for participant video research

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://research-video-security-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team building on recordings of real people needs to spot security gaps before a feature
ships. Paste the design in plain words, and this app lists the risks its rules find, with the
text behind each one, and a fix and an alert for each open gap.

**Live demo: [research-video-security-review.demo.tanglement.ai](https://research-video-security-review.demo.tanglement.ai)**

The sample designs and the research platform are invented.

![A held release with its open gaps, fixes and detections](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-video-security-review/docs/main.webp)

## Try it

1. Press **Review the AI interview-summary design**. The verdict holds the release, and each open gap shows the sentence that opened it.
2. In the sample list pick **Interview summaries, hardened version**, then press **Review**. The same feature, with its controls written down, ships.
3. Open **Weekly risk report**. It lists the open gaps across the sample designs, with a fix-by date and the alert to add.
4. Go back to **Design review**, tick **write the note with the model** and press **Review the AI interview-summary design** again. When a model answers with text, its note appears, marked "Check passed" or "Rejected".
5. Type your own design in the text box and press **Review**.

## Screens

| Screen | What it does |
|---|---|
| Design review | Pick a sample or paste a design, then read the verdict and findings |
| Weekly risk report | Open gaps in the sample designs, grouped by risk, with due dates |
| Rules | The risks, their OWASP category, severity and standard fix |

## How the AI is kept honest

- **Code decides the findings.** Text patterns, with a fixed severity for each risk, decide the gaps and verdict. The model only writes a note. The limit is the patterns: a risk or control in unusual words is missed.
- **A finding shows its evidence.** It quotes the matching sentence or line that opened the risk, and a closed one also quotes the control.
- **Some "no" wording is caught.** "There is no rate limit" leaves the gap open. The check looks only a short way before the control, so "Rate limit: no." wrongly closes it.
- **The model's note is checked.** It passes only if it cites an open gap by id, cites no other id in brackets and has no other plain digits. A number written in words passes, and rejected text is still shown, labelled.
- **A fix comes with a detection.** Each risk in the list carries one standard fix and one monitoring rule. The app does not install either.

![The model note with the result of the code check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-video-security-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Review rules]
  J[Risk and design JSON files] --> R
  A --> N[Note job] --> G[Model gateway]
  N --> C[Note check]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| API | FastAPI with Pydantic, served by Uvicorn |
| Page | One static HTML file with its own script |
| AI | Optional, over a chat completions gateway |
| Data | Two JSON files, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn rvsr.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser. To enable the model note, set `LLM_GATEWAY_URL` to a chat completions gateway that needs no key and no model name. Without it, the page keeps the summary written by code.

## Technical details

- **Rules:** `src/rvsr/data/threats.json` holds 13 risks mapped to the OWASP web list and the OWASP list for language model applications, each with trigger and control patterns.
- **A control counts anywhere:** a matching sentence closes the gap even if it is about another part of the system. "The logs are encrypted at rest" closes the video bucket gap.
- **Verdict:** an open high-severity gap holds the release. Only medium gaps means ship with tickets.
- **Due dates:** 7 days for high and 30 for medium, counted from today, so they move each day the report is opened.
- **Privacy:** there is no login and no database.
- **Input:** a design must be 20 to 4000 characters.
- **Tests:** cover the sample designs, negated controls, the due dates, the note check and the API. No test calls a model.
- **Not included:** scanning code or cloud accounts, and replacing a reviewer. The sample designs are a regression check, not an accuracy measure.
