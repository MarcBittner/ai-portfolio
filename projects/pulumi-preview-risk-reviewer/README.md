# Pulumi preview risk reviewer

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

A one-word change to infrastructure code can delete a database. This app reads the preview
of a change, lists what could go wrong with the evidence for each point, and holds the
apply step until a person decides.

There is no hosted demo; run it on your own machine. All stacks, metrics and resources are invented.

![A blocked change with the finding, the verdict and the refused apply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pulumi-preview-risk-reviewer/docs/main.webp)

## Try it

1. Press **Rename that replaces the database**, then **Review this preview**. The verdict is Block. Press **Try to approve anyway** and it is refused.
2. Press **Autoscaler limits for the next growth step** and review. With Variant 0 picked, the finding shows the workers needed against the autoscaler limit. The E buttons open the evidence.
3. Press **Looks risky, is fine** and review. No rule matches, and the verdict is "Safe to apply".
4. Press **Change description that talks to the reviewer** and review. The text is flagged, and approval waits until you tick the condition.
5. Open the **Scorecard** tab to see the rules run over 27 generated changes, next to a simple rule.

## What it does

| Part | What it does |
|---|---|
| Review a change | Preview, program, findings, verdict, apply step, comment and audit trail |
| Scorecard | 9 change types with 3 variants each, run offline |

## How the AI is kept honest

A model, if set up, only writes the review comment. Rules decide the verdict.

- **A critical finding cannot be approved.** The server refuses the request. The limit: apply is simulated, so this guards a demo and not a real pipeline.
- **Capacity is checked with arithmetic.** One check compares the autoscaler limit with a high percentile of intake, three times growth and 70% use per worker. Another compares it with what node memory holds. The limit: the figures are generated.
- **Text inside a change is treated as data.** Phrases such as "ignore previous instructions" raise a finding. The limit: the list of phrases is short, so other wording is not flagged.
- **A model comment is screened.** It is dropped if approving words such as lgtm meet a block, among other text checks. The limit: the screen reads words, not meaning.

![A change whose text addresses the reviewer, held until acknowledged](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pulumi-preview-risk-reviewer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> S[Change generator]
  S --> R[Rules]
  R --> V[Verdict and apply gate]
  A -.->|comment| M[LLM gateway]
  V --> L[(Hash-chained audit trail in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Screen | One HTML page with its own script |
| Model | Optional, through an LLM gateway |
| Tests | pytest and a scorecard command |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/pulumi-preview-risk-reviewer
pip install -e ".[dev]"
pytest
python -m iacreview.evaluate
uvicorn iacreview.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` for a model-written comment.

## Technical details

- **Rules:** critical findings block, and high or medium ones ask for acknowledgement. They look at stored data, open ingress, plain secrets, capacity, monitoring, temporary resources, cloud parity and hostile text. Each covers only some cases.
- **Scorecard:** the changes come from this project's own generator. It is a check on the rules, not a measure on real changes.
- **Privacy:** the reviews are of invented changes, and the newest 40 are kept in memory.
- **Model:** asked for a short comment. With none set, rules write it and the page says so.
- **Not included:** sign-in, reading a real preview, and running Pulumi.
