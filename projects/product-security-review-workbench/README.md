# Reviewing designs and bug reports for security gaps

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://product-security-review-workbench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Before a team builds a feature, someone should ask how it could be abused. This demo reads a
short design description, lists the risks it leaves open, and sorts a batch of bug reports so that
a repeated mistake gets one shared fix.

**Live demo: [product-security-review-workbench.demo.tanglement.ai](https://product-security-review-workbench.demo.tanglement.ai)**

The freight platform, its designs and its bug reports are invented.

![A design review with open gaps and the sentences that triggered them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/product-security-review-workbench/docs/main.webp)

## Try it

1. On **Design review** press **Review the first sample**. It shares shipping documents by public link, and four threats show as open gaps.
2. Pick `Carrier status webhooks` in the list and press **Review**. Both triggered threats are addressed and the tier is a self-serve checklist.
3. Open **Bounty triage** and press **Triage the 17 reports**. One card groups three reports from three services into a single fix.
4. Click report R03. The reporter said high, the code says critical, and the points behind that are listed.
5. Open **Eval** to read precision and recall for each threat and the regression gate.

## Screens

| Tab | What it shows |
|---|---|
| Design review | Threats, the sentence that triggered each and the review tier |
| Bounty triage | Computed severity, status, duplicates and shared problem classes for the sample reports |
| Eval | Scores on labelled designs and reports, compared with a recorded baseline |
| Paved road | The reference fix listed for each threat |

## How the AI is kept honest

Triggers, scores, tiers and triage are plain code. A model is optional and only writes a short summary.

- **Each finding quotes its trigger.** You can disagree with the sentence instead of a score. The limit: a control is also found by keyword, so "There is no ownership check" counts as addressed.
- **A model summary is checked for ids and digits.** It is rejected if it cites no id, cites an unknown id in the `[T01]` or `[R01]` form, or has digits 0 to 9 elsewhere. The limit: number words and false statements pass.
- **Repeated problems can be grouped.** A group needs three or more reports of one class, from two or more services, and a listed fix for the class. The limit: duplicates and reports marked needs info do not count, and the class comes from keyword rules.
- **The eval compares its scores with a baseline.** A lower score fails the command. The limit: the labelled set is small and the rules were tuned on it, including the holdout part.

![Bug reports with computed severity and one grouped fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/product-security-review-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Design review rules]
  A --> T[Triage rules]
  A --> E[Eval against labels]
  A -->|optional summary| M[Model gateway]
  C[Command line] --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional gateway, set by `LLM_GATEWAY_URL` |
| Storage | No database; counters and model jobs are kept in memory |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/product-security-review-workbench
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m psrw.evaluation
uvicorn psrw.api:app --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Threat library:** 15 threats, each with a STRIDE category, severity, trigger patterns, control patterns and a fix.
- **Weak matching:** patterns can match parts of words. For example, the word "platform" can count as a database control, because it contains `orm`.
- **Score and tier:** an open gap scores 6 if high and 3 if medium, plus 2 each if the text names an outside party or sensitive data. The top tier needs a high gap plus an outside party, or a score of 12 or more.
- **Severity:** points come from the problem class and a few phrases. 9 or more is critical, 7 and 8 high, 4 to 6 medium.
- **Your own text:** the design box holds up to 4000 characters, and very short text is not reviewed. The triage button does not read your text; it works on the sample reports.
- **Privacy:** when a gateway is set, a design summary sends it the tier and up to four open gaps with id, title, severity and fix text. A triage summary sends grouped classes, report ids and fix texts. Both send the first forwarded address, or else the caller's. The design text is not in the prompt.
- **Model replies:** tick **write the summary with the model** to ask. A run with no open gap or no grouped class does not call it. An unset or unreachable gateway leaves the code-written summary. A reply of an unexpected shape can leave the job unfinished, and the page waits before giving up.
- **Tests:** pytest covers severity, duplicates, grouping, the summary check, some endpoints and the eval gate.
- **Not included:** reading real tickets, scanning code, or replacing a reviewer.
