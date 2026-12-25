# Pipeline security stage gate

[![Live demo](https://img.shields.io/badge/live_demo-offline-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/devsecops-pipeline-stage-gate)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before software is released, someone has to check that its build pipeline scans the code, keeps
secrets safe and does not give the deploy job too much power. You describe a pipeline as a short
list of facts, and this app says whether it passes, needs review, is blocked or lacks information.

**Live demo: [none running at present, use the code](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/devsecops-pipeline-stage-gate)**

The sample pipelines are invented.

![A blocked pipeline with the rule table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/devsecops-pipeline-stage-gate/docs/main.webp)

## Try it

Start it with the commands under Run it, then open http://localhost:8040.

1. The page opens on the complete pipeline, already checked: it shows PASS.
2. Press **Wildcard deploy role**. The verdict is BLOCK, and rule R6 fails with the fact that failed it.
3. In the **Facts** box, change `deploy_role_wildcards` to 0 and press **Run the check**. The verdict becomes PASS.
4. Press **Missing config: abstain**. Two facts are absent, so the verdict is NEEDS-INFO.
5. Press **Run the labelled-case eval** to see recall and precision for each verdict.

## What it does

| Part | What it does |
|---|---|
| Pick a case | A list of sample pipelines, with shortcut buttons |
| Facts | The pipeline described as editable JSON |
| Verdict table | The verdict, each rule with its status and evidence, and a plain explanation |
| Eval | Scores the sample cases against their labels |

The rules cover code scanning, dependency scanning, image scanning, infrastructure scanning, a secrets manager, the deploy role, runtime scanning, how fast critical findings are fixed, blocking of known-exploited flaws, and alerting.

## How the AI is kept honest

- **The verdict comes from rules.** Rules are data in `spec.json`, each comparing one fact with a required value or list. The model is not asked for the verdict. Limit: the rules trust the facts you type and inspect no real pipeline.
- **Cited rule ids are checked.** A model explanation is marked rejected if it holds no id written like [R6], or one such id that did not fail. Limit: the rejected text is still shown, and the words around the ids are not checked.
- **The model is asked only about failures.** From the page, it is called when the box is ticked and the verdict is block or review. Limit: the box is disabled without a gateway, so a local run without one shows only the built-in explanation.

![The model explanation with its check result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/devsecops-pipeline-stage-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rule checker]
  S[(spec.json rules and cases)] --> R
  A -.failing rules.-> G[Model gateway]
  G -.explanation.-> V[Cited id check]
  V --> A
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI with Pydantic, run by Uvicorn |
| Page | One HTML file with its script inline |
| Data | A JSON file of rules and labelled cases |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/devsecops-pipeline-stage-gate
./run.sh setup
./run.sh test
./run.sh eval
PYTHON=.venv/bin/python ./run.sh serve
```

To ask a model, set `LLM_GATEWAY_URL` to a gateway that takes chat requests with no key and no model name.

## Technical details

- **Order of verdicts:** needs-info first, then block, review and pass. A failed block rule blocks; a failed review rule asks for review.
- **Cases:** 15 labelled samples across the four verdicts, with 10 rules.
- **Eval gate:** the eval command in `run.sh` fails if overall accuracy falls below the figure stored in `baseline.json`.
- **Privacy:** no database. A model call carries a visitor id taken from `X-Forwarded-For` or your address, and the values you typed for failing rules.
- **Known fault:** a value of the wrong type, such as text where a number is expected, can break the request and leave the page on "Checking...".
- **API:** the page calls `/api/config`, `/api/cases`, `/api/check` and `/api/eval`.
- **Not included:** reading a real CI system or cloud account, logins, and saved history.
