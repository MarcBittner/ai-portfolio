# Vision Workflow Spec Builder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vision-workflow-spec-builder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A factory wants a camera system to send doubtful parts to a person, and has only a few scored
examples to start from. This app turns them into an inspection workflow with a cut-off score, or
says what is missing or in conflict.

**Live demo: [vision-workflow-spec-builder.demo.tanglement.ai](https://vision-workflow-spec-builder.demo.tanglement.ai)**

All parts, scores and labels are invented. No camera or detector is connected.

![A verified workflow proposal for scratched bottle caps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vision-workflow-spec-builder/docs/main.webp)

## Try it

1. Choose **Scratches on bottle caps** and press **Run it**. The cut-off is 58, the lowest score of a defective example, and 36% of parts go to a person.
2. Press **Deploy workflow (simulated)**. The **Audit** table records the approval. Nothing is deployed.
3. Choose **Review budget too small for the data** and press **Run it**. Catching each defective example would send 54% of parts to review, above the 20% allowed, so the proposal is to flag a conflict.
4. Choose **Only good parts supplied** and press **Run it**. With no defective example, the app asks for examples and sets no cut-off.
5. Under **Bad proposals**, press **Threshold 70: one defect would pass**. It is rejected, with the reason.

## What it does

The page is a single screen.

- **Cases:** six example sets, from a clean one to sets with no defects or an unsure label.
- **Result:** the proposal, the checks that code ran on it, and the next steps.
- **Bad proposals:** six wrong answers written by hand, to watch the checks reject them.
- **Audit and Eval:** approve or reject decisions, and an offline test of the cases and the wrong answers.

## How the AI is kept honest

- **Code recomputes the numbers.** A model proposal is shown as verified only if its decision, cut-off and review share match what code works out from the examples.
- **The written reason is not fact-checked.** Code only requires text of 1 to 300 characters. A reason that states a wrong number passes.
- **A rejected answer is usually replaced.** When the text from the first brace of the reply to the last is not valid JSON, or a check fails, the page says why and shows the code's proposal. Some badly formed replies fail the request instead.
- **The label says who proposed.** Without "Ask the model first", code alone builds the proposal and no model is called.

![A rejected bad proposal beside the eval table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vision-workflow-spec-builder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules from the examples]
  A -.on request.-> G[Shared model gateway]
  G --> V[Checks against the rules]
  R --> V
  V --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn |
| Page | One static HTML file with a plain script |
| Model | An optional chat-completions gateway |
| Tests | pytest, and an offline evaluation script |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/vision-workflow-spec-builder
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate    # exits 1 if a case fails
uvicorn gate.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to turn on the model. Without it, "Ask the model first" reports that no model is set and shows the code's proposal.

## Technical details

- **Asking instead of building:** no defective example, or a label other than ok or defect, means asking for examples, with no cut-off.
- **Rules:** otherwise the cut-off is the lowest score among defective examples, and the review share is the rounded percentage of parts scoring at or above it. A share above the case's limit is a conflict. A workflow built on fewer than three defective examples carries a warning rule.
- **Workflow:** five fixed steps: take in images, detect defects, apply the cut-off, route to review, write an audit log.
- **Buttons:** the deploy button also appears under a conflict or a request for examples. Approving there records the decision, and nothing is deployed.
- **Privacy:** there is no sign-in and no database. Decisions are held in memory, shared by visitors of one server, and lost on restart. A model call sends the chosen case and the request's forwarded or network address to the gateway.
- **Limits:** run numbers repeat after 200 runs, so on a busy server an approval can record another run. A zero-miss cut-off on a handful of examples says nothing about real parts. The evaluation tests the rules on cases written for this project, not accuracy on real data.
