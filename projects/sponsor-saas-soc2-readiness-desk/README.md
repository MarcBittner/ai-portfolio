# SOC 2 readiness desk for a sponsorship analytics product

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sponsor-saas-soc2-readiness-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For a new software company whose first large customer has sent a security questionnaire. The app
tests a made-up system, ranks what it finds into a plan and answers the questions from that evidence.

**Live demo: [sponsor-saas-soc2-readiness-desk.demo.tanglement.ai](https://sponsor-saas-soc2-readiness-desk.demo.tanglement.ai)**

The system, its customers and all numbers are invented.

![Readiness score and the risk register](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sponsor-saas-soc2-readiness-desk/docs/main.webp)

## Try it

1. With the nine weaknesses ticked, press **Run readiness review**. Readiness shows 0 of 13, and the risk register lists what each probe saw.
2. Press **Apply the weeks 1-2 fixes and rerun**. Eight weaknesses are unticked and the score becomes 11 of 13.
3. Under the questionnaire, press Q2, about keeping one customer's data from another. The verdict is Yes.
4. Tick tenant leak, press **Run readiness review** and press Q2 again. The verdict turns to No.
5. Type "do you run a bug bounty?" and press **Answer this**. No control matches, so no answer is drafted.

## What it does

| Part | What happens |
|---|---|
| The system under review | Nine weaknesses you can switch on or off |
| Readiness | Which of the 13 criteria have a finding against them |
| Risk register and plan | Findings ranked by impact times likelihood, each with a fix and a time |
| Answer the prospect's questionnaire | Eight set questions, or your own |
| Does the review find what is there? | A stored test report of the probes and the answer check |

## How the AI is kept honest

- **Code decides Yes, Partial or No.** The verdict comes from the probe results for the question's controls. A control only covers what its probe tests.
- **The model's wording is checked for some faults.** Code refuses some wording, such as the word certified. Other false claims can pass, so read the text against the verdict.
- **A typed question with no matching keyword gets no drafted answer.** Matching is by keyword, so a question can be taken for one it is not.
- **Risk order comes from a fixed rubric.** Impact is set per weakness and likelihood from the probe's result or a set value. The weights are a judgment, not a measurement.

![An answer to a questionnaire question with its verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sponsor-saas-soc2-readiness-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> S[Made-up system]
  S --> P[Probes]
  P --> R[Control map and risk register]
  R --> Q[Questionnaire verdict]
  Q -.->|facts| M[Language model gateway]
  M -.-> V[Answer check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, pydantic, uvicorn |
| Probes | Plain Python, with a small least-squares fit for the forecast test |
| Page | One static HTML file |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest
uvicorn srd.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to the base address of an OpenAI-compatible gateway that needs no model name or key. Without it a template answers.

## Technical details

- **Probes:** some run code against the made-up system, and others only read its settings.
- **Criteria:** twelve SOC 2 ids and one added for the forecasting model.
- **Eval:** each weakness alone on three seeds. The weaknesses and probes were written together, so it guards the code and does not measure accuracy on real systems.
- **Not included:** an audit, any certification, a real system to probe and sign-in.
