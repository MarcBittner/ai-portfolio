# GKE and GCP security gate

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team wants to stop risky cloud changes before production. This app reads
the text of a `terraform plan`, blocks changes its rules call dangerous, and quotes matching
lines. It also proposes fixes for a made-up cloud estate.

No live demo is running. Run it locally.

The cloud estate, with its names, counts and prices, is invented.

![Findings on the invented cloud estate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gke-gcp-security-gate/docs/main.webp)

## Try it

1. Press **1. Analyze the foundation**. Five findings appear, including a database port open to the whole internet.
2. Press **2. Try the unsafe change (blocked)**. Deleting the firewall rule fails a check: 1,420 real connections in 7 days would be dropped. Press **Approve** to see the refusal land in the audit log.
3. Press **3. Fix it in a safe step**, then **Approve** and **Apply (simulated)**. The rule now allows only the partner range, and four findings remain.
4. Press **4. Gate a GKE and Terraform plan in CI/CD**. The sample cluster plan is blocked for three reasons, each with its line number. Choose "The same cluster with the guardrails met" in the list and press **Review plan**. It passes.
5. Press **5. Evidence and eval** to see a control table and the scores of the built-in test.

## What it does

| Part of the page | What it does |
|---|---|
| Foundation now | Counts and a table of accounts, firewall rules, databases, Terraform state and the pipeline |
| Findings | Problems found, most urgent first |
| Proposed change | The diff, the effect, the checks, and a smaller step where one exists |
| Audit log | Approvals, refusals and simulated applies for your browser tab |
| Review a Terraform plan | A sample or pasted plan, checked by ten rules |
| Compliance evidence (SOC 2) | Four controls, counted from the current estate |
| Eval | Scores the estate detectors and seven of the ten plan rules on labelled cases |

## How the AI is kept honest

The model is optional, set by `LLM_GATEWAY_URL`, and only rewords explanations.

- **The rules decide before the model is asked.** Verdicts come from plain Python, and the reply is only shown as text. The limit: that text can still be wrong.
- **A reply with a new figure of two or more digits is dropped.** It must already appear in the facts or, for plans, in the built-in advice. Commas are ignored, and single digits and numbers written as words are not checked.
- **Your pasted plan text is not sent to the model.** The model is sent the add, change and destroy counts, the verdict, rule names and line numbers. The limit: the gateway does get those, and your network address.
- **Apply is refused without an approval.** Apply also runs the checks again. The limit: an approval is tied to the change's name, and other requests take a list of applied changes that needs no approval.
- **The plan gate reads one line at a time.** It quotes up to 160 characters of each match. A range on its own line, as Terraform usually prints lists, is missed.

![A blocked firewall change with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gke-gcp-security-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Estate model, findings and checks]
  A --> P[Plan rules]
  A -->|facts| X[Explain and number check]
  X -.->|optional| G[Model gateway]
  A --> M[(Approvals and audit log in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file, no build step |
| Model | Optional gateway with a chat completions endpoint |
| Data | Built into the code, no database |
| Tests | pytest |

## Run it

```bash
cd projects/gke-gcp-security-gate
./run.sh setup
./run.sh test
./run.sh eval
./run.sh demo    # findings in the terminal
./run.sh serve   # http://127.0.0.1:8023
```

## Technical details

- **Estate:** rebuilt on each request from a fixed starting state plus the applied changes the page sends. Nothing is changed in a real cloud.
- **Sessions:** approvals and the audit log live in memory, for up to 300 sessions, and are lost on restart.
- **Plan rules:** `0.0.0.0/0` on a firewall or GKE cluster, an owner or editor role, a destroyed or replaced SQL instance, disk, bucket or dataset, a new service account key, a public bucket, a literal Secret Manager value, a privileged container, legacy node metadata and an image without a digest. A new key needs approval; the other nine block.
- **What they miss:** in-place updates are mostly judged by the old value. A replaced key and `::/0` are also missed.
- **Plan size:** up to 30,000 characters. The first 8 matches are listed, so a blocking line can be left off the list; the verdict counts them all. A sentence that is not a plan passes too.
- **Evaluation:** all but one test estate, and the plans, are generated by code written alongside the detectors. No case covers the three GKE rules, and it is not a benchmark.
- **Limits:** no pipeline step is included, a role is a flat set of permissions, and traffic is two counters.
