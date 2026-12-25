# Cross-chain bridge trust-assumption checker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bridge-trust-assumption-checker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A bridge that moves money between two blockchains is only as safe as its settings: who has to
sign, how long it waits, and how fast money can leave. This app takes those settings, shows
what is unsafe, and checks a proposed fix with plain arithmetic before a person approves it.

**Live demo: [bridge-trust-assumption-checker.demo.tanglement.ai](https://bridge-trust-assumption-checker.demo.tanglement.ai)**

All bridges and numbers are invented.

![A bridge configuration with its broken assumptions listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bridge-trust-assumption-checker/docs/main.webp)

## Try it

1. Press **One operator runs most validators**. The page lists what is broken, such as a signature count below two thirds and no outflow cap.
2. Press **Use the rule planner**. You see a fixed configuration, each check, and the figures before and after. **Ask the model** does the same through a model.
3. Press **Approve**. You get the configuration and a short list of invariants to test.
4. Press **Try a risky change by hand**. It is blocked, and pressing **Approve** on it is refused.
5. Press **Hardened bridge**, then **Run evaluation** to see the offline test cases.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Four prepared bridges, with fields you can edit and an **Analyze** button |
| What the checks find | Who can forge a message, finality margin, worst-case 24 hour outflow and the findings |
| Proposed change | A proposal from the model, the rule planner or a hand-made risky change, with each check |
| Approved output | The new configuration, invariants and the latest audit entries |
| Evaluation (offline paths) | Scores the analysis, the change checks and the rule planner |

## How the AI is kept honest

- **A proposal is only five numbers and settings.** Signatures, confirmations, replay protection, hourly cap and upgrade delay are read from it, and code judges them. The limit: the facts about the bridge are whatever was typed in.
- **A setting may not get weaker.** Signatures, confirmations, replay protection and delay may not go down, and an existing cap may not go up. The limit: where there is no cap yet, adding one of any size passes this rule, and the next one has to catch it.
- **The result must also pass the assumptions.** They include signatures from at least two thirds of validators. Confirmations are twice the deepest reorg or more, replay is bound to nonce and chain id, the daily outflow is at most 25% and the delay at least 48 hours. The limit: confirmations and delay have no upper bound, so a delay of a million hours passes.
- **A blocked proposal cannot be approved.** The server refuses it. The limit: passing means these rules hold, not that the bridge is secure.
- **It runs without a model.** The rule planner answers instead. The limit: its proposal can be blocked too, for example with three validators of which one operator runs two.

![A risky change blocked, with each failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bridge-trust-assumption-checker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> N[Analysis of the bridge]
  A -->|optional| G[Model gateway]
  A --> R[Rule planner]
  G --> C[Checks in code]
  R --> C
  C -->|passed| P[Person approves]
  P --> L[(Audit list in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file |
| Model | Optional, behind a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/bridge-trust-assumption-checker
pip install -e ".[dev]"
pytest -q
python -m btrust.evaluate
uvicorn btrust.api:app --port 8000
```

Then open http://localhost:8000. Set `LLM_GATEWAY_URL` before the last line to have
**Ask the model** call a model.

## Technical details

- **Cap floor:** an hourly cap under 0.1% of locked value is rejected, since it would block normal withdrawals.
- **Retry:** a plain-text reply, or a proposal the checks block, is asked for once more. Other broken replies fall back to the rule planner or fail.
- **Fallback:** with no gateway, a well-formed address that does not answer, or an answer from the offline tier, the rule planner answers and the page says so.
- **Model:** the request carries no key and no model name, so the gateway must supply both.
- **Privacy:** with a gateway set, the request sends it the bridge's numbers and an address for the visitor (an `x-forwarded-for` entry, or the connection's).
- **State:** the last 200 proposals and 50 approvals are kept in memory and lost on restart. Approving a proposal again while it is still in that list records nothing. There is no sign-in.
- **Evaluation:** the cases were written for these rules and it exits 1 on a failure. It does not score a model.
- **Not included:** reading settings from a chain, smart contract analysis, or changing a real bridge.
