# Security operations remediation desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-ops-remediation-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security teams get more alerts than they can read, and the loud ones are often harmless.
This desk ranks a day of alerts from plain evidence, asks for approval before containing a
device, and tracks the fixes so the same thing is harder to repeat.

**Live demo: [security-ops-remediation-desk.demo.tanglement.ai](https://security-ops-remediation-desk.demo.tanglement.ai)**

The 48 laptops, people and alerts are invented. No real device or account is touched.

![The ranked case queue with one case open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-ops-remediation-desk/docs/main.webp)

## Try it

1. On **Case queue**, press the top case. A table lists each signal and its weight.
2. Press **Explain**, then **Simulate a wrong model note**. The invented number fails the check and the template text is shown.
3. Press **Propose containment**, then **Apply without approval**. It is refused. Press **Approve**, then **Apply**.
4. Open a case marked close and press **Propose containment**. It is refused because the evidence says close.
5. On **Device policy**, load "Block unsigned programs in Downloads" from the sample list and press **Roll out**. The canary ring passes, the early ring breaks a third of its devices, and the rollout is rolled back.

## Screens

| Screen | What it does |
|---|---|
| Case queue | Cases ranked as contain, investigate, needs info or close |
| Device policy | Draft a rule, check what it would hit, roll it out in rings |
| Remediation | Fix steps for the teams that own them, a lesson and closure |
| Eval | Scores six generated fleets against the answer key, with a simpler rule for comparison |
| Audit and ops | Action log, counters, and a reset button |

## How the AI is kept honest

- **Code scores, the model words.** Each case gets its score and verdict from weighted signals, not from a model. The limit: on the signed-program credential dump the trusted signature cancels the warning, and the case is left as needs info.
- **Containment waits for an approval.** Applying a proposal that is not approved is refused. The limit: there is no sign-in, so anyone who can reach the server can approve.
- **At most three devices are isolated.** A further isolation is refused until one is released or the session is reset. The limit: the sample data has only three contain cases, so the page never asks for a fourth.
- **Digits in a model note are checked.** A note with a new run of digits, one that is not in the case facts, is replaced by the template. The limit: figures built from known digits, numbers in words, wrong words and facts joined wrongly pass.
- **A risky policy is stopped.** A policy must start with the canary ring, and a ring that breaks more than 10% of its devices halts it. The limit: rules that only require encryption or a current sensor are counted as breaking nothing.

![A policy rollout halted at the early ring and rolled back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-ops-remediation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Generated fleet and alerts] --> T[Scoring and cases]
  P[Single HTML page] --> A[FastAPI routes]
  A --> T
  A --> C[Approvals, policy, remediation]
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, pydantic, uvicorn |
| Page | One static HTML file |
| State | In memory |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/security-ops-remediation-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m secopsrem.evaluate
uvicorn secopsrem.api:app --port 8000
```

Then open http://localhost:8000 in a browser. Without `LLM_GATEWAY_URL` the notes and policy drafts come from templates.

## Technical details

- **Verdicts:** a score of 6 or more is contain, 3 or more investigate, 0 or more needs info, and below 0 close. A case takes its highest-scoring alert.
- **Cases:** an alert joins a case when it is within 90 minutes of that person's previous alert in the case.
- **Policy guard:** a blocking rule on unsigned programs that would hit more than 20% of devices in scope is refused in block mode, though audit mode accepts it.
- **Closure:** a ticket closes only after its fix steps are marked done and a lesson is filed against a sample policy.
- **Eval limit:** the alert generator and the scorer were written together, so the results do not show how it would do on unknown attacks.
- **Privacy:** state is shared by all visitors and cleared on restart. With a gateway set, model requests carry case facts or your policy text, and a visitor address.
- **Tests:** one test still looks for an earlier page title and fails; the others pass.
- **Not included:** real sensors or identity systems, sign-in, a database.
