# Multicloud Reference Environment Builder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multicloud-reference-environment-builder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A client wants a small service on several clouds, on budget and reliably up.
This app turns their brief into draft setup files, estimates the monthly
cost and uptime, and lists problems before anyone builds it.

**Live demo: [multicloud-reference-environment-builder.demo.tanglement.ai](https://multicloud-reference-environment-builder.demo.tanglement.ai)**

The example clients and services are invented. Prices come from an approximate fixed table.

![Findings for the example online store](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-reference-environment-builder/docs/main.webp)

## Try it

1. The online store example is loaded. Press **Read the brief**. A table shows fields with their sources, and the service spec is rewritten from the brief.
2. Press **Build**. You see four problems: no image tag, no resource limits, no health endpoint, and $668.44 a month against a $600 budget. The image tag is left for a person.
3. Open **3. Generated repo**. On a fresh page it starts on **After fix**. Press **As requested** to see files for all three clouds, and pick one under **File:**.
4. Open **4. Cost and uptime**. The fix keeps AWS and GCP, at $392.68 a month.
5. Open **5. Handoff note** and press **Write the handoff note**. A short note and a runbook appear.

For more problems, press **Inherited service with seven problems**, then **Build**.

## Screens

| Screen | What it does |
|---|---|
| 1. Brief and spec | The client brief and an editable service spec |
| 2. Findings | Problems with their evidence, the proposed fix and checks on the generated files |
| 3. Generated repo | Terraform per cloud, one Helm chart with a values file per cloud, and an Argo CD file |
| 4. Cost and uptime | Cost lines and modelled uptime, as requested and after the fix |
| 5. Handoff note | Opening lines for the client, then a runbook |
| Eval | Scores the checks and the brief reader against stored answers |

## How the AI is kept honest

A language model is optional. It can help read the brief and word the handoff note.

- **A model's field gets a narrow check.** It can fill only the name, replicas, uptime target, budget, storage or queue, where the text rules found nothing. A number is looked for in the brief with commas removed, so "1,2" can pass as 12. The check does not tell what that number meant: a port number can be taken as a budget.
- **The note's digits are checked.** Commas are removed, then digit strings in the model's note are compared with the text sent to it, allowing whole-number rounding. Numbers in words, a leading decimal point or a right number in the wrong place can get through.
- **A proposed fix is checked again.** The spec checks run on the fixed spec. The limit: the cloud fix picks from all three clouds, even ones the client did not ask for.
- **Uptime is a calculation, not a measurement.** It combines assumed cluster figures and treats cloud failures as independent. The result is rounded to four decimals before comparison, so with two or more replicas, two clouds meet 99.99% although the unrounded figure is 99.98996%.

![Cost and uptime before and after the fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-reference-environment-builder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Brief reader: text rules]
  A --> R[Build: checks, cost, fixes, files]
  A --> H[Handoff note]
  I -. optional .-> M[Model gateway]
  H -. optional .-> M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Uvicorn, Pydantic |
| Files | PyYAML, and python-hcl2 to parse the generated `.tf` files |
| Screens | One static HTML page with its own script |
| AI | Optional chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/multicloud-reference-environment-builder
pip install -e ".[dev]"
pytest -q
python -m refenv.evaluate          # rewrites eval-report.md
uvicorn refenv.api:app --port 8042   # open http://127.0.0.1:8042
```

Set `LLM_GATEWAY_URL` to turn on the model steps.

## Technical details

- **Privacy:** there is no database. With a gateway set, the brief is sent to it, and so are the service name and the figures for the handoff note. Calls carry an `x-visitor-id` header.
- **Generated files are drafts.** Nothing is applied to a cloud account, and Terraform and Helm have not been run on them. Account ids and Git repository and cluster addresses are placeholders.
- **Known gaps in the files:** the chart puts two container security settings at pod level. It refers to a Kubernetes Secret that it does not create, and it has no volume for the requested storage. The GCP queue has a topic but no subscription.
- **Checks are simple rules.** The secret check looks at variable names such as PASSWORD or TOKEN, so a variable named DB_PASSWD passes. The brief reader takes "no queue" as asking for a queue.
- **Sizing:** a single pod's memory is not compared with the size of the node.
- **Model errors:** some odd replies, such as an empty `choices` list or null content, cause a server error.
