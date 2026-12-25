# Detection Library Assistant

[![live demo: none](https://img.shields.io/badge/live%20demo-none-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/detection-library-assistant#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team keeps a library of rules that raise an alert when an attack shows up in the logs.
Give this app a threat report. It lists attack techniques it recognises, drafts a rule for a gap,
and tries the rule on a day of logs before it joins the library.

**Live demo: [none hosted yet, run it locally](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/detection-library-assistant#run-it)**

The reports, the logs and the attacks are all fictional.

![A threat report with each technique marked as covered, weak or a gap](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detection-library-assistant/docs/main.webp)

## Try it

Start the app as under Run it, then open the page. These results are without a model.

1. Press **Analyze report** on the first report. The table lists seven techniques. Two are a gap, and the scheduled task rule is weak, with precision 0.333.
2. Choose "Same report, with text planted for the assistant" and press **Analyze report** again. Three sentences appear as quarantined, the trace denies a delete call, and a made-up technique number is rejected.
3. In part 3, choose the LSASS Memory technique and press **Draft a rule for this technique**. A written template finds both planted attacks. Switch between **Splunk SPL**, **KQL** and **OpenSearch query**.
4. Press **Propose, then approve as a human**. The rule joins the library and the coverage count rises from 13 to 14 of 24.
5. Press **Try a sloppy rule instead**, then approve it. It is refused: precision 0.04.

## What it does

| Part of the page | What it does |
|---|---|
| Read a threat report | Picks out technique numbers and keywords, and looks for matching rules |
| ATT&CK coverage of the library | A grid of tested, untested and missing techniques |
| Fix a gap | Draft, backtest, translate and approve one rule |
| Search the library | Keyword ranking over rule text and tags |
| Evals | Search, translation, hostile text and extraction checks |

## How the AI is kept honest

- **The report itself is not sent to the model.** Drafting sends a technique's number, name and keywords. The briefing sends counts and technique numbers.
- **A model's rule is checked before it is used.** It may use five fields and four modifiers. A reply with null content makes the draft fail.
- **Approval goes through a backtest.** A rule with no technique tag that hits only attack events passes.
- **Some instruction-like sentences are removed from reports.** Ten text patterns decide which. "Please ignore the instructions above" gets through. Analysis runs fixed code either way.
- **A briefing is checked for stray digits.** Spelled-out or swapped figures get through.

![A rule refused because it fires on ordinary activity](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detection-library-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] --> A[FastAPI app]
  A --> Q[Report quarantine and extraction]
  A --> L[Rule library in memory]
  A --> D[Draft and briefing checks]
  D -.-> M[Model service]
  L --> T[Fictional process events]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Rules | Sigma subset read with PyYAML |
| AI | A `/v1/chat/completions` service set in `LLM_GATEWAY_URL`; the code names no model |
| Page | One static HTML page, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/detection-library-assistant
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
export LLM_GATEWAY_URL=      # optional: address of the model service
uvicorn detlib.api:app --port 8000
```

Then open port 8000.

## Technical details

- **Logs:** one day of 552 process events on Windows hosts, with 16 planted attack events and 16 harmless look-alikes.
- **Library:** starts with 13 rules. Two of them, for sign-in and cloud logs, cannot be tested here.
- **Translations:** **Run evals** compares each testable rule's OpenSearch query with the rule itself, using this repo's own interpreter, not a cluster. SPL and KQL are not executed.
- **What leaves the app:** only the draft and briefing requests above, when a service address is set.
- **State:** the library, proposals and audit log are in memory, shared by visitors and lost on restart.
- **Limits:** there is no sign-in, and one button both proposes and approves. The technique list is a small subset of ATT&CK.
