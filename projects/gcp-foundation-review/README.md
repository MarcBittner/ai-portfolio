# Google Cloud foundation review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gcp-foundation-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Cloud accounts collect risks: an open database port, old keys, short backups. This app checks a sample Google Cloud setup, proposes
each fix with a diff and a safety check, and asks for approval before a simulated apply.

**Live demo: [gcp-foundation-review.demo.tanglement.ai](https://gcp-foundation-review.demo.tanglement.ai)**

The setup is invented. No cloud account is touched.

![Findings on the sample cloud setup](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gcp-foundation-review/docs/main.webp)

## Try it

1. The page opens with five findings, most urgent first. **1. Analyze the foundation** scrolls to them.
2. Press **2. Try the unsafe change (blocked)**, then **Approve**. Deleting the open firewall rule is refused, because 1,420 real connections would be dropped. The refusal is written to the audit log.
3. Press **3. Fix it in a safe step**, then **Approve** and **Apply (simulated)**. The rule now admits only the observed partner range. Open the Terraform finding: **Open this smaller change** gives waves of 8, 4 and 1, and the last resource is approved as it is.
4. Press **4. Review a Terraform plan**. A sample plan is held, with the offending lines quoted. Pick another plan and press **Review plan**, or paste one and press **Review pasted plan**.
5. Press **5. Evidence and eval**.

## What it does

| Part | What it does |
|---|---|
| Foundation now | Counts and a row per account, firewall rule, database, Terraform state and pipeline |
| Findings | Open firewall ports, broad roles, weak database recovery, pipeline gaps, Terraform drift |
| Proposed change | Diff, effect, safety checks and, for some blocked changes, a smaller path |
| Audit log | Approvals, applies and refused checks for your session |
| Review a Terraform plan | Rule verdict with line numbers |
| Compliance evidence (SOC 2) | Four controls, pass or fail, with a JSON download |
| Eval (offline, reproducible) | Detector scores on generated setups and labelled plans |

## How the AI is kept honest

- **Code decides, the model explains.** Findings, checks, diffs and verdicts come from Python functions that make no model call. Limit: the meaning of a model's sentences is not checked.
- **Model figures are checked.** With commas removed, each run of two or more digits must appear in the computed text. Limit: numbers in words and forms like 9e9 pass, and a listed figure can be tied to the wrong thing.
- **A blocked change is refused.** The server refuses approval when a safety check fails, and refuses an apply whose change name was not approved. Limit: approval is kept by name, not by effect, and the page keeps the applied list, which the server does not compare with its approvals.
- **Plans are judged by four rules.** Limit: they are text matches. A source written over several lines, a tainted database, a viewer role changed to editor and text that is not a plan all pass.
- **It answers without a model.** With no gateway the computed text is shown and labelled. Limit: some malformed replies, such as an empty list of choices, fail the request, and the page falls back to the computed text.

![A blocked change and the smaller one offered instead](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gcp-foundation-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> F[advise.py: findings and safety checks]
  F --> S[sim.py: permissions, costs and state]
  A --> S
  A --> V[evaluate.py: scores]
  A --> P[planreview.py: plan rules]
  A --> E[explain.py: figure check]
  E -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn, one static HTML page |
| State | Server memory for approvals and the log, the page for applied changes |
| AI | Optional chat-completions gateway, called with the standard library |
| Tests | pytest on the rules, the API, the figure check and the evaluation |

## Run it

Needs Python 3.11 or newer and bash.

```bash
cd projects/gcp-foundation-review
./run.sh setup     # makes .venv and installs
./run.sh test
./run.sh demo      # findings in the terminal
./run.sh eval
./run.sh serve     # http://127.0.0.1:8023
```

For model-written explanations, set `LLM_GATEWAY_URL` to a gateway that accepts
chat-completions requests. The request sends no key and no model name.

## Technical details

- **Safety checks:** number of accounts changed, observed permissions still covered, projects touched, live traffic, service projects, added backup cost, resources per apply, replacements, state lock, a deploy in progress and a dry run. Two more, observed sources covered and nothing destroyed, are fixed at pass.
- **Privacy:** approvals and the audit log are held in memory for up to 300 sessions. With a gateway set, the app sends it computed facts about a finding, or the counts, verdict, rule names and line numbers of a plan, plus the visitor's address. The pasted plan text is not forwarded.
- **Evaluation:** the sample setup, 60 generated ones and 100 labelled plans. The generators were written alongside the detectors, so it is not a benchmark.
- **Data:** the sample setup is in `data.py`.
- **Not included:** IAM conditions, inheritance, flow logs, plan JSON, a Google Cloud connection.
