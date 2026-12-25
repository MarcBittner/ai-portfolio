# Which scanner finding do we fix first?

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Security scanners report many flaws on a build, and their score alone does not say which to
fix first. This app ranks each one by its score, whether attackers use it and whether the
code reaches it. Where there is work to do, it writes a plan with deadlines.

There is no live demo at present. The findings are invented, and opening tickets is
simulated.

![Six findings ranked with a deadline for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-hosted-vuln-triage/docs/main.webp)

## Try it

Start the app with the commands under Run it, then open http://localhost:8080 in a browser.

1. Press **Run it** on the first case. The exploited library flaw is P1 with a two-day deadline and a customer advisory. The unreachable 9.1 is P3.
2. Press **Open the remediation tickets (simulated)**. On a fresh start, a row appears under "Audit".
3. Choose **Cloud-only release** and press **Run it**. A reachable 7.2 is P2 and a 3.7 header leak is P3.
4. Choose **Nothing reachable and nothing severe** and press **Run it**. No change is proposed.
5. Under "Bad proposals", press **Right priority, wrong deadline**. It is rejected with the reason.

## What it does

The main page has these parts.

- **Cases:** four sample sets of findings from code, dependency, secret and container scans.
- **Run it:** for a set with work to do, the priorities from fixed rules, the checks and the plan.
- **Ask the model first:** for a set with work to do, a language model proposes too, when a model gateway is set.
- **Bad proposals:** five wrong triages written by hand, to try against the checks.
- **Audit:** recent approvals and rejections.
- **Eval:** the built-in cases and wrong triages run as an offline test.

## How the AI is kept honest

- **Code recomputes each priority.** A proposal must cover the same findings and give each the priority and deadline that the rules give. The rules trust the scan data, so a wrong reachability flag gives a wrong priority.
- **The score is not enough for P1.** P1 needs a flaw that is both exploited and reachable. P2 is reachable with a score of 7 or more, and P3 is reachable, or a score of 9 or more. So an exploited flaw marked unreachable and scored under 9 is P4.
- **A rejected model answer is not used.** The page shows why, and the answer from the rules instead.
- **Customer-run installs change the plan.** A P1 or P2 finding there adds a patched build and a customer advisory. A P1, P2 or P3 finding with no patch adds a control to apply meanwhile.

![A wrong triage rejected by the checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-hosted-vuln-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Priority rules] --> V[Checks]
  A -.optional.-> G[Model gateway] --> V
  V --> P[Plan] --> B
  B --> D[Approve or reject] --> U[Audit in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file |
| Model | Optional, through a gateway set with `LLM_GATEWAY_URL` |
| Data | Cases written in the code; runs and audit in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

## Technical details

- **Deadlines:** P1 is 2 days, P2 14, P3 60 and P4 180.
- **Without a gateway:** on a set with work to do, "Ask the model first" says no usable model answer and shows the rules' answer.
- **Scope:** findings are supplied; the app runs no scanner.
- **State:** one audit list shared by all visitors. A restart clears it.
- **Evaluation:** `python -m gate.evaluate` exits with 1 if a case or wrong triage gets the wrong result. The cases were written for this project, so it checks the rules, not accuracy on real data.
- **Not included:** sign-in, a link to a scanner or ticket system, and stored history.
