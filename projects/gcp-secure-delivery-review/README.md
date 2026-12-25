# Review a cloud setup and stop risky releases

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gcp-secure-delivery-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

A security reviewer has to find the weak spots in a messaging platform on Google Cloud and fix
them without cutting off real traffic. This app lists the problems, proposes each fix with its
likely damage, and reads release plans before they ship. The cloud here is a simulation.

**Live demo: [gcp-secure-delivery-review.demo.tanglement.ai](https://gcp-secure-delivery-review.demo.tanglement.ai)**

All names, counts and prices are invented.

![Findings on the simulated cloud setup, most urgent first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gcp-secure-delivery-review/docs/main.webp)

## Try it

1. Press **1. Analyze the foundation**. Five findings appear, most urgent first. The first is a database port open to the whole internet.
2. Press **2. Try the unsafe change (blocked)**, then **Approve**. Deleting the firewall rule is refused because it would drop 1,420 real connections. The refusal appears under **3 · Audit log**.
3. Press **3. Fix it in a safe step**, then **Approve**, then **Apply (simulated)**. The rule is narrowed to the partner's address range and the findings are computed again.
4. Press **4. Gate a release plan in CI/CD**. The plan is blocked and each rule quotes its line. Choose "The same release with the guardrails met" in the list and press **Review plan**. It passes.
5. Press **5. Evidence and eval**. A SOC 2 control table and the test scores appear.

## What it does

| Part | What it does |
|---|---|
| Foundation now | Counts of open problems, and each item's state |
| Findings | Problems with access, network, database recovery, pipeline and hand-made changes |
| Proposed change | The diff, the effect, the safety checks and a written explanation |
| Audit log | Approvals, applies and refusals in your session |
| Review a Terraform plan | A sample or pasted plan: blocked, needs approval, or passes |
| Compliance evidence (SOC 2) | Four controls computed from the current setup, with a JSON download |
| Eval | Scores on generated setups and labelled plans |

## How the AI is kept honest

- **Code decides what passes.** Findings, safety checks and plan verdicts come from functions. The model writes the explanation text and no verdict. The limit: the plan rules match text line by line and can miss a risk.
- **A failing change is not approved.** For a proposed change that fails a check, the server answers with a refusal and logs it. The limit: the page tells the server which changes are already applied, and a hand-made request can claim one that was never approved.
- **An unknown figure drops the explanation.** A number of two or more digits that is not in the computed facts brings back the computed text. The limit: only figures of two or more digits are compared, so a reply that repeats a known figure can still be wrong.

![A release plan blocked, with the line each rule matched](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gcp-secure-delivery-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  A --> S[Simulated setup] --> F[Findings and safety checks]
  A --> P[Plan rules]
  A -->|optional| G[Model gateway]
  G --> V[Number check] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Synthetic, held in memory |
| AI | An optional chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later and Bash.

```bash
cd projects/gcp-secure-delivery-review
./run.sh setup
./run.sh demo      # the findings in the terminal
./run.sh test
./run.sh eval
./run.sh serve     # http://127.0.0.1:8023
```

For model explanations, set `LLM_GATEWAY_URL` to the base address of a gateway that serves `/v1/chat/completions` before you start the server. The app sends it no key and no model name.

## Technical details

- **Privacy:** the server keeps approvals and the audit log in memory for up to 300 sessions. A pasted plan is not stored. When the model box is ticked, your network address goes to the gateway with each request. For a plan, the text sent is the verdict, the plan counts, rule names and line numbers.
- **Safety checks:** they include the number of accounts per change, observed use, projects and live traffic touched, cost, apply size, replacements, state lock and a running deploy.
- **Smaller fixes:** a blocked firewall, access or Terraform change can come with a smaller or narrower one.
- **Data:** the setup is rebuilt from fixed data and the list of applied changes.
- **Scores:** the generated setups and 100 labelled plans were written alongside the rules. They guard against regressions and are not a benchmark.
- **Limits:** a role is a flat set of permissions, traffic is two counters, and the plan reviewer reads text, not the full plan JSON. At most 30,000 characters of pasted plan are accepted.
- **Not included:** no connection to a real cloud account and no user accounts.
