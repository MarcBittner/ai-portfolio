# Legacy estate to AWS cutover planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://legacy-estate-aws-cutover-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team has servers that were set up by hand, and needs to move them to AWS without breaking
what depends on what. This app takes a list of those servers, suggests where each could run on AWS or hands it to a person,
orders the move, and writes the starting infrastructure files.

**Live demo: [legacy-estate-aws-cutover-planner.demo.tanglement.ai](https://legacy-estate-aws-cutover-planner.demo.tanglement.ai)**

The estates, hosts and notes are invented.

![A cutover plan with an AWS target and a reason for each host](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legacy-estate-aws-cutover-planner/docs/main.webp)

## Try it

1. Leave **orders platform (12 hosts)** selected and press **Plan**. The table gives each host an AWS target or marks it for manual review, and says who decided and why. With a model connected, this can take a while.
2. Press the **Terraform**, **CloudFormation**, **Jenkinsfile** and **Consul checks** tabs. A badge above them shows the lint result for the generated Terraform.
3. Read the runbook: hosts in waves that follow their dependencies, how data is copied and for how long, and how to roll back. Press **Write the customer summary**.
4. Press **Load the hand-built sample**, then **Lint**. The page lists problems such as an open SSH port, a password in the code and a public database.
5. Press **Run eval** to see placement results per target. Then pick **dependency cycle (error case)** and press **Plan**. The page names the loop instead of planning it.

## What it does

One page in five sections.

| Part | What it does |
|---|---|
| Plan the cutover | Places hosts and shows for each who or what decided, or that a person must |
| Generated artifacts | Terraform, CloudFormation, a Jenkinsfile and Consul health checks |
| Cutover runbook | Waves, data copy estimates, what to verify and the rollback |
| Lint a hand-built Terraform file | Checks pasted Terraform against eight rules |
| Eval | Scores placement on labelled hosts and checks the linter, without a model |

## How the AI is kept honest

- **Rules go first.** For placement, the model is asked only about hosts whose role and engine do not settle the answer. It reads their operating system, ports and notes.
- **A note keyword beats the model.** When the start of the notes holds a known word such as spark or nfs and the model says something else, the keyword is used. A keyword can be wrong too.
- **A vague guess goes to a person.** With no keyword, an answer of ec2, ecs or manual-review is not taken as a placement. A more specific answer can be accepted, so it can be wrong.
- **A summary with new digits is thrown away.** Each run of digits in the model's text has to appear in the facts sent. It does not check numbers written as words, that a number is used for the right thing, or that the text is complete.
- **The generator is held to the same lint.** A test runs the generated Terraform for the sample estate through the page's linter. The linter reads text patterns and is not a Terraform validator.

![The lint findings for a hand-built Terraform file](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legacy-estate-aws-cutover-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> V[Inventory check and wave order]
  V --> R[Role rules and note keywords]
  R -->|hosts with no rule| M[Model gateway, optional]
  R --> G[File generators and runbook]
  M --> G
  G --> L[Linter]
  A -->|pasted file| L
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, one static HTML page |
| Ordering | graphlib from the standard library |
| Model | A chat completions endpoint set with `LLM_GATEWAY_URL`, optional |
| Tests | pytest, plus an offline eval in `evaluate.py` |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
python -m estate.evaluate
uvicorn estate.api:app --app-dir src --port 8040
```

Then open the address it prints. `python -m estate.lint` followed by a file name lints one Terraform file. Without a model, rules and keywords place what they can and the rest goes to a person.

## Technical details

- **Input:** a list of at most 40 hosts with id, operating system, role, database engine, ports, dependencies, data size and notes. The page offers three samples; your own list goes to the API.
- **Output limits:** CloudFormation covers only the EC2 and RDS hosts and names the rest. A host sent to a person gets no resource block. Consul checks are written only for hosts with a listed port, although the runbook can mention a check for a host that has none.
- **Placeholders:** the Terraform holds values starting with REPLACE that must be filled before use.
- **Copy time:** data size over an assumed 500 Mbit/s link.
- **Privacy:** the app stores nothing. When a model is set and the model box is ticked, details of hosts with no rule, including their notes, plan totals for the summary and the visitor's network address can be sent to it.
- **Not included:** no scan of real servers and no connection to an AWS account.
