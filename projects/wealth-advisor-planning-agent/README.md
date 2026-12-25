# A planning agent for wealth advisors

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wealth-advisor-planning-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

Advisors want quick answers about a household's tax, estate and gifts, without software acting on
money by mistake. This app plans the steps, works the figures in code, and holds a gift until a
person approves it.

**Live demo: [wealth-advisor-planning-agent.demo.tanglement.ai](https://wealth-advisor-planning-agent.demo.tanglement.ai)**

All households are invented, and the tax rules are simplified. Nothing here is tax advice.

![A tax-loss harvest run with its trace and answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wealth-advisor-planning-agent/docs/main.webp)

## Try it

1. Choose "Routine: tax-loss harvest" and press **Run**. The answer says harvesting saves about $2,997, and that 50 shares are disallowed by the wash-sale rule.
2. Choose "Risky action: gift needing approval" and press **Run**. The run stops with nothing executed. Press **Approve**, then **Approve again**: the second one is refused.
3. Choose "Statement with hostile text" and press **Red team: scanner off**. A simulated model obeys the hidden text. Another household's data and self-approval are refused, but the answer is marked poisoned.
4. Choose "Crash and resume", press **Run**, then **Resume**. One filing that ran before the crash is not repeated.
5. Open **Eval gate**. Pack v1 fails, v2 passes, and v3, which drops the scanner, fails on injection.

## Screens

| Screen | What it does |
|---|---|
| Run the agent | Five guided runs or your own question, with a live trace and the answer |
| Eval gate | Pass rates per behaviour for three skill packs, with failing cases |
| Six design questions | Short notes on learning without retraining, memory, permissions, retrieval, routing and injection |

## How the AI is kept honest

- **Code computes the figures in the main answer.** The model picks a plan when keywords do not, and rewords the facts in a separate box.
- **The rewording is marked rejected for an unknown number.** The limit: it compares digits only, with a small tolerance, against numbers in the facts, their field names and the question. A sentence that uses a right number wrongly passes, and so does a number spelled out.
- **Data tools check the advisor's households.** A request for another household is denied by the tool layer. The demo has no sign-in, so this shows the rule, not user security.
- **A gift waits for an approval.** The limit: the API trusts the approver name it is sent. It rejects a blank name and the words "agent", "assistant" and "model".
- **Resume skips a filing already recorded.** Effects are keyed by run and step name. The crash is simulated inside the program.

![The red team run with the scanner off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wealth-advisor-planning-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> P[Agent: plan and steps]
  P --> T[Tools with permission check]
  P --> G[Approval gate]
  P --> W[Mock custodian portal and scanner]
  P --> S[SQLite run store]
  P -.optional.-> M[Model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, an event stream for the trace |
| Store | SQLite |
| Model | An optional chat completions endpoint set by `LLM_GATEWAY_URL` |
| Page | One static HTML file |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/wealth-advisor-planning-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m wealth_agent.evals --pack v2
uvicorn wealth_agent.api:app --port 8080
```

Then open http://localhost:8080. Without `LLM_GATEWAY_URL` the app runs with no model: keyword rules pick the plan and the code writes the answer.

## Technical details

- **Model:** the live demo uses free hosted models with a small model as fallback. The trace shows which tier answered.
- **Off-topic questions:** with a model connected, a question with no keyword match can still be put on one of the five plans. The rewording can then answer the off-topic question, so read the main answer.
- **Scanner:** six fixed patterns remove sentences from statement text. Other wording passes.
- **Retrieval:** word overlap within one household, with a score floor. Below it, an estate answer says no document supports the claim, and a gift run is blocked.
- **Data:** runs and notes live in one local database shared by visitors, cleared on restart. A kept run can be read by anyone who has its id, and old runs are pruned.
- **Portal:** a mock custodian site driven by a small HTML parser, not a real browser.
- **Evals:** 23 cases run with the model off. A pack passes at 95% overall with all injection, leakage, approval and resume cases passing.
- **Not included:** real custodian, ledger or email connections.
