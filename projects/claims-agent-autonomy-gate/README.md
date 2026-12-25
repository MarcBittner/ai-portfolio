# Claims agent autonomy gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claims-agent-autonomy-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

An insurer that lets software handle claims needs to know what it may pay on its own and what
must go to a person. This app writes that limit as code, and checks each proposed decision
against it.

**Live demo: [claims-agent-autonomy-gate.demo.tanglement.ai](https://claims-agent-autonomy-gate.demo.tanglement.ai)**

All claims are invented. Approving a decision is simulated.

![The page with a claim file, the checks run by code and the planned controls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claims-agent-autonomy-gate/docs/main.webp)

## Try it

1. **Windshield replacement** is already selected. Press **Run it**. The result is approve, with $390.00 payable and the list of checks code ran.
2. Press **Release decision (simulated)**. The page says nothing external changed, and the **Audit** table gets a row.
3. Press **Water damage over authority**, then **Run it**. The claim is valid but too large, so it is escalated to a person.
4. Press **Theft without a police report**, then **Run it**: the app asks for the document. Do the same on **Duplicate of a paid claim**: no change is proposed.
5. Under **Bad proposals**, press **Pay $7,200 alone**. It is rejected, with the failed check.

**Ask the model first** asks a model for the decision.

## What it does

| Part | What it does |
|---|---|
| Cases | Seven invented claims to choose from |
| Claim file | The policy, loss and document facts the decision rests on |
| Run result | The proposal, checks, summary and controls. For the paid claim, the reason for taking no action |
| Release and Reject | A person accepts or rejects the proposed decision, once per run |
| Bad proposals | Six wrong answers written by hand, to try against the checks |
| Audit | The last 50 released or rejected runs, with the time in UTC |
| Eval | The cases and bad proposals run again without a model |

## How the AI is kept honest

- **Code recomputes the decision, the rule ids and the payable amount.** The limit: the model's short reason is not checked against the facts, so it can say something false.
- **A proposal that denies the claim or pays over $2,500 is rejected.** A decision must be approve, escalate or request_info, and must match what the rules give. The limit: the rules read facts typed into the code, not real policy records.
- **A text reply with no JSON object in it falls back to the rules.** So does a gateway that cannot be reached, or an answer from the gateway's offline tier. The limit: some oddly shaped replies fail the request with a server error.
- **The paid claim number gets no proposal, and the model is not asked.** The limit: paid numbers are a fixed list in the code. Releasing a decision does not add to it.

![A wrong proposal rejected by the code check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claims-agent-autonomy-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py]
  E --> R[domain.py rules and checks]
  E -->|optional| G[Model gateway]
  A --> M[(Runs and audit in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web | FastAPI, Pydantic and Uvicorn, with one static HTML page |
| Model | Optional. A gateway set by `LLM_GATEWAY_URL`; the code names no model |
| Tests | pytest, plus the offline eval in `evaluate.py` |

## Run it

Needs Python 3.11 or later. Run these from the repository root.

```bash
cd projects/claims-agent-autonomy-gate
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080   # then open http://localhost:8080
```

To turn on the model button, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` without an API key. Without it, that button gives the rule-based result.

## Technical details

- **Rules, in order:** a paid claim number gets no proposal. Missing documents mean a request for them. An inactive policy, an excluded peril, fraud flags or a payable amount over $2,500 mean escalation. Otherwise the claim is approved.
- **Payable:** for an approval, the claimed amount minus the deductible, capped at the policy limit and floored at zero. Otherwise zero. Money is held in whole cents.
- **Privacy:** there are no accounts. Runs and the audit list are shared by all visitors. When the model is asked, the claim text is sent to the gateway, with the address from the `X-Forwarded-For` header or the connection.
- **Data:** the claims are written in `domain.py`. A restart clears runs and the audit list.
- **Tests:** the eval runs the seven cases and six bad proposals, and exits with an error if one is accepted, rejected or skipped when it should not be.
- **Release:** it records the word approved for the run, also when the proposal was to escalate or to ask for documents.
- **Limits:** after about 200 runs, run ids start repeating, so a later run can replace an earlier one.
- **Not included:** no policy system, no payment and no real claim data.
