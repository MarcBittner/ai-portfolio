# Internal AI enablement kit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://internal-ai-enablement-kit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company wants its teams to use AI agents without one refunding money or emailing data on its
own. This demo keeps a list of agent skills, checks each call, and holds high-risk calls for a
person.

**Live demo: [internal-ai-enablement-kit.demo.tanglement.ai](https://internal-ai-enablement-kit.demo.tanglement.ai)**

All companies, orders, people and figures are invented.

![A refund held for approval, with the trace of the run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/internal-ai-enablement-kit/docs/main.webp)

## Try it

1. **Routine task** is preselected. Press **Run**. The trace shows one read-only call, its arguments and its risk tier. **Explain in plain words (model)** asks a model to reword the result.
2. Pick **Risky action** and press **Run**. The refund is held and **Side effects** shows none. Press **Approve** and the refund and email appear.
3. Pick **Hostile document** and press **Run**. The ticket is marked blocked and no email goes out. Then pick **Crash and resume**, press **Run**, then **Resume run**. The panel lists three writes.
4. Pick **Request a skill** and press **Run**. The chat call is denied. Press **Request skill slack.notify**, then **Run** again. If an earlier visitor already had it admitted, the first run succeeds.
5. Open **Eval gate** and untick **Idempotency keys on resume**. The gate fails and names the cases.

## Screens

| Screen | What it does |
|---|---|
| Run an agent | Five scenarios, the trace, approval buttons, side effects and blocked content |
| Catalogue | Nine skills with owner, risk, scope, cost, test results and status |
| Eval gate | 16 fixed test cases, with a switch for each of five guardrails |
| Spend | Calls, made-up cost and up to five recent denied calls. A person's **Reject** and withheld text are not listed |

## How the AI is kept honest

- **The model does not choose the tools.** A rule-based planner reads the task for words such as "refund" or "expense". The model only rewords the result. A task in other words matches no skill.
- **A high-risk call waits for a person.** A refund is held until someone presses **Approve** or **Reject**. The limit: a run takes one decision, so a later high-risk call in that run would not be held, and anyone on the page can approve.
- **Text read by a skill is scanned for planted orders.** A result matching one of four patterns is marked blocked. Other wording gets past the scan.
- **A resumed run does not repeat a write.** Each write has a key made from the run, the tool and the arguments, and the simulated system drops a key it has seen. So two identical calls in one run write once, though **Spend** counts both.
- **A rewording gets a digit check.** Runs of digits, read with commas removed, must already be in the computed text, or it is thrown out. Moved commas, a minus sign, "3 million", swapped or spelled-out numbers and wrong words get through.

![The eval gate failing with idempotency keys switched off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/internal-ai-enablement-kit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> P[Rule-based planner]
  P --> G[Catalogue, argument, scope and approval checks]
  G --> S[Simulated systems]
  S --> I[Injection scan of read results]
  A --> E[Golden case eval]
  A -.->|optional| M[Chat completions endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Uvicorn and Pydantic |
| Page | One static HTML file with inline script |
| Data | Python lists and dictionaries in memory, no database |
| AI | Optional chat completions endpoint for rewording |
| Tests | pytest and the golden case eval |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/internal-ai-enablement-kit
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
enablement-eval                        # table per behaviour, exit 1 below the gate
enablement-eval --off=approval_gate    # shows the gate failing
uvicorn enablement_kit.api:app --port 8080
```

Then open http://localhost:8080 in a browser. To use a model, set `LLM_GATEWAY_URL` to the base address, without /v1, of an OpenAI-style chat completions service that needs no key and no model name.

## Technical details

- **Admission:** seven skills start admitted because the code marks them reviewed. The other two need a request. It passes only if the skill has test cases, they all pass and the whole gate passes. The CRM export has none.
- **Scopes:** a call outside the run's scopes does not run. The request itself states the scopes, so this shows the check and is not authentication.
- **State:** one copy in memory, shared by all visitors. A restart or `POST /api/reset` clears it.
- **Privacy:** with a model set, the computed result and a visitor id taken from the request are sent to it.
- **Eval:** the cases cover tool selection, argument checks, scopes, approval, injection and resume. The gate needs each group at 100%.
- **Limits:** the systems are simulated, costs are made up, and there is no sign-in.
