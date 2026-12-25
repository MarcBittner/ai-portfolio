# Design Review to Tracked Findings

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://design-review-findings-tracker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security review risks often go unfixed. This app reads a short description of
a planned system, finds risks it leaves open and tracks each with an owner and a deadline.

**Live demo: [design-review-findings-tracker.demo.tanglement.ai](https://design-review-findings-tracker.demo.tanglement.ai)**

All designs are invented.

![Four findings filed from a design, with owners and deadlines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-review-findings-tracker/docs/main.webp)

## Try it

Press **Reset demo** first: the demo state is shared by visitors.

1. Press **Review the crawler design and file findings**. Four high findings appear, each with an owner and a due date. Click one to see its triggering sentence and a fix.
2. Press **Ask the agent to act on the first finding**. Four of five proposals are refused with a reason. The fifth is marked queued for a person, though the finding does not change.
3. Press **Retest the first finding against the fixed design**. It becomes verified, and the panel quotes the sentence that states the control.
4. Press **Accept the next risk for 30 days**, then **Jump 45 days**. The exception expires, the finding reopens, and the open findings show as overdue.
5. Press **Have the model write the update**. Text from the model appears with the result of a code check. Without a model, the page says so.

## What it does

| Part of the page | What it does |
|---|---|
| Design review | Ten sample designs or your own text. **Review** shows gaps and stated controls; **File open gaps** creates findings |
| For security leadership | Counts, a summary written by code, and the optional model note |
| Findings | The list, one ticket per finding, **Accept risk** and retest |
| Agent proposals | Five fixed suggestions to try on a finding |
| Eval gate | Gap detection scored on ten labelled designs |

## How the AI is kept honest

- **A model writes the optional note and nothing else.** Findings, deadlines and statuses come from code and ten threat rules in a JSON file. Limit: the rules match sentence patterns, not meaning.
- **The note is checked before it is marked as passed.** It must cite at least one id in the form [F-001], cite only findings that were open when you asked, and contain no digits 0 to 9 outside those ids. Limit: a number written in words, or a wrong statement about a finding, passes. Rejected text is still shown, marked rejected.
- **Agent proposals leave findings unchanged.** A proposed close or acceptance runs through the function a person's action uses, then the finding is put back. A severity cut is refused outright. Limit: the five proposals are written in the code. No agent or model produces them.
- **A high risk can be accepted only under the name of the head of security.** It also needs a reason of 20 characters or more and an end within 90 days. Limit: the name is typed text. There is no sign-in.
- **A retest needs the revised text to mention the risk and state a control.** Limit: it is a pattern match, so for the crawler, "A worker fetches the URL. We have no egress proxy." also passes.

![An exception that expired and reopened its finding](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-review-findings-tracker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Review rules: threats.json]
  A --> T[Tracker, in memory]
  T --> R
  A -->|open findings, on request| G[Model gateway, optional]
  G --> C[Note check] --> B
```

A gap is a trigger sentence with no control sentence for that threat.

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, uvicorn, one static HTML page |
| Data | JSON files for threats and designs; findings in memory |
| AI | An optional chat completions endpoint, for the leadership note |
| Tests | pytest, an offline eval |

## Run it

Needs Python 3.11 or newer. No model is required.

```bash
cd projects/design-review-findings-tracker
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m drft.evaluation
uvicorn drft.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to turn on the model note.

## Technical details

- **Deadlines:** 14 days for high findings, 45 for medium. Medium risks can also be accepted by an engineering director.
- **Duplicates:** a threat is filed once per design title. Your own texts share one title, so a second one adds only threats not already filed.
- **Eval:** precision and recall of gap detection over ten designs, with a floor of 90%. The designs were written alongside the rules, so it catches regressions and says nothing about real documents.
- **Model call:** the app sends no key and no model name, so the gateway has to supply both. A gateway that cannot be reached or returns an HTTP error leaves the code-written summary.
- **Data:** one shared state, lost on restart. The demo date starts at 2026-01-05 and **Reset demo** returns to it. A jump made once the date is in 2030 or later first clears the findings.
- **Limits:** 100 findings, 4000-character designs.
- **Not included:** ticket links, sign-in, a database.
