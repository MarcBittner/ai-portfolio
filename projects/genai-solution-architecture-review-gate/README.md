# Architecture review gate for generative AI designs

[![Live demo: offline](https://img.shields.io/badge/live_demo-offline-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/genai-solution-architecture-review-gate)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A review board has to hold many AI system designs to the same standards, such as where data is
processed and who approves a change. This app takes a short list of facts about a design and
says block, review, pass or needs-info, with the rule behind it.

**Live demo: [none published, run it from the source](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/genai-solution-architecture-review-gate)**

The designs are invented.

![A blocked design with each rule and the fact it was judged on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/genai-solution-architecture-review-gate/docs/main.webp)

## Try it

Run the app (see Run it) and open http://localhost:8040. The compliant case is already checked.

1. Press **Residency breach**. The verdict is BLOCK, and rule R2 shows the fact that failed it.
2. In the **Facts** box, change `"region_ok": false` to true and press **Run the check**. The verdict becomes PASS.
3. Press **Two review items**, then **Unknown fact: abstain**. The first asks for review on two rules. The second answers NEEDS-INFO.
4. Press **Run the labelled-case eval** to compare all 15 sample designs with their expected verdicts.

## What it does

| Part | What it does |
|---|---|
| Pick a case | A list of 15 sample designs and four shortcut buttons |
| Facts | The design as editable JSON |
| Run the check | Judges ten rules and explains the result in fixed text |
| Eval | Verdicts per class, with recall and precision |

## How the AI is kept honest

A model is optional. It is asked to explain a block or review verdict.

- **Rules decide the verdict.** Ten rules in a data file are compared with the facts. The limit: the app judges what is typed, not the real design.
- **A missing fact gives needs-info.** A rule whose field is absent or null reads "unknown", and that outranks block. The limit: values are loosely checked. the plain text "no drift" satisfies the monitoring rule, an empty fallback passes, and a value of the wrong type can end in an error.
- **The model's rule ids are checked.** A text answer is marked rejected unless it cites a failing rule in the form `[R1]`, and cites no other in that form. The limit: the words are not checked, other ways of naming a rule are not read, and a rejected answer is still shown.
- **Sample designs guard the rules.** The `eval` mode of `run.sh` fails if the share of right verdicts drops below the stored baseline. The limit: the designs and their answers were written for these rules.

![A design with a missing fact answered with needs-info](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/genai-solution-architecture-review-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[spec.json rules and cases] --> C[Rule checker]
  A --> C
  A -.block or review.-> M[Model gateway]
  M --> V[Rule id check]
  A --> E[Eval against baseline.json]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Rules | One JSON file |
| Page | One static HTML file with plain inline scripting |
| Model | Optional, through a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/genai-solution-architecture-review-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
./run.sh eval
./run.sh serve
```

Set `LLM_GATEWAY_URL` to enable the tickbox that asks the model.

## Technical details

- **Rules:** model access through a gateway, data residency, redaction of personal data, access-aware retrieval and approval of writes can block. An eval step, monitoring, a fallback, an availability target of 99.9 or higher and safe handling of repeated events ask for review.
- **Verdict order:** needs-info, block, review, pass. A known blocking failure is still listed in the rows when the headline says needs-info.
- **Fixed explanation:** for block and review it is built from the rule file, with up to three failing rules. Pass and needs-info have their own short texts.
- **Model:** with the box ticked and a verdict of block or review, the request to the gateway includes a title, the failing rules with their facts and the visitor's address. For facts posted by the page, the title is "Custom input".
- **Data:** no database. Edited facts are not saved.
- **Not included:** reading a design document or diagram, sign-in, a record of decisions or an exception process.
