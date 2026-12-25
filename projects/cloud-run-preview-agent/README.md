# Preview environments for pull requests, with limits

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-run-preview-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that handles medical claim disputes wants each pull request to get a test environment before review. This app plans that environment, blocks risky settings, and checks the new code once the settings pass.

**Live demo: [cloud-run-preview-agent.demo.tanglement.ai](https://cloud-run-preview-agent.demo.tanglement.ai)**

The pull requests and claims are invented. Deploy and traffic are simulated.

![An agent run stopped by a failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-run-preview-agent/docs/main.webp)

## Try it

1. Choose #102, **Compute the IDR filing deadline in the dispute API**, and press **Run the agent**. The agent finds that the service would be public, closes it and plans again. Then one deadline check fails, because the code skips weekends but not federal holidays.
2. Press **Push the fix commit**. The verdict reads **Ready for your review**. Press **Approve and promote** to see traffic go to 10%, 50% and 100%.
3. Press **Write the PR comment**. A comment appears, and under it who wrote it.
4. Choose #103, **Draft payer letters from real claim history**, and press **Run the agent**. It asks for a copy of the production database, so nothing is deployed and the app waits.
5. Press **Use synthetic data instead**. The agent adds the missing expiry and the preview is ready for review.

## What it does

| Part | What it does |
|---|---|
| **Pull requests** | Offers three invented pull requests. |
| **What the preview asks for** | Four tick boxes: public URL, production data, no expiry, 20 instances. |
| **Agent run** | Lists the steps, the verdict and the next buttons. |
| **Evidence** | Shows policy findings and the plan, and after the gate passes, the checks and code. |
| **Tear down preview** | Clears the run's results and says the preview was torn down. The removal is simulated. |

## How the AI is kept honest

- **The agent follows written rules and fixes three of them.** It closes a public URL, adds an expiry and lowers the instance count, without asking. A plan with production data stops for a person first, with nothing fixed. The limit: the model plays no part in these decisions, and the rules cover only what [gate.py](src/previewagent/gate.py) lists.
- **The policy gate reads the plan, not the request.** It judges the resource changes in the Terraform plan. The limit: apart from deletions it looks at a few resource types, so an IAM binding resource that lists all users is not caught.
- **A model may write the comment, and code checks the draft.** A draft that leaves out a finding name or a failed check name gives way to a fixed template. The limit: the verdict is not checked, so a draft that calls a failed preview ready can pass.
- **The server refuses to promote a preview that is not ready.** It runs the gate and checks again for the request it gets. The limit: it keeps no record of a run or an approval, so a direct request that says the fix was pushed is accepted.

![The fixed check, the code and the plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-run-preview-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Terraform files] --> S[Plan script]
  S --> P[Committed plan files]
  B[Browser] --> A[FastAPI app]
  A --> R[Agent run]
  R --> P
  R --> G[Policy gate]
  R --> C[Code checks]
  A --> W[Comment writer]
  W -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| Infrastructure | Terraform with the Google provider |
| State | No database |
| Model | Optional, through a model gateway |
| Packaging | Dockerfile |
| Tests | pytest |

## Run it

Needs Python 3.11+.

```bash
cd projects/cloud-run-preview-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn previewagent.app:app --port 8080
```

Then open http://localhost:8080.

## Technical details

**Plans.** The app reads committed plan files for the 48 combinations of pull request and settings, so it does not run Terraform. [make_plans.py](scripts/make_plans.py) writes them. With `--check`, which [ci.sh](ci.sh) runs, it compares the plans for the three default requests.

**Code under test.** The pull request code is a set of functions in [changes.py](src/previewagent/changes.py). Pushing the fix switches to the deadline function that knows a short list of holidays.

**Gate in a pipeline.** `python -m previewagent.gate plan.json` prints findings and exits 1 when there are any.

**Privacy.** The app has no sign-in. When `LLM_GATEWAY_URL` is set, asking for a comment sends the gateway the preview number, verdict, rule names, failed check names and the first address in the forwarded-for header.

**Limits.**

- No cloud account is connected. Nothing is applied, deployed or torn down.
- There is no webhook from a code host, so you pick the pull request on the page.
- The production database is only a name in the plan.
- The draft's length is not checked, so an empty draft can pass.

**Tests.** pytest checks that each committed plan draws the expected findings, the agent's stops, promotion, the comment check and the gate command.
