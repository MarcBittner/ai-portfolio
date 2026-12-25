# A readiness check for running AI models in production

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-workload-readiness-assessor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team about to run AI models on cloud servers can leave access too wide, costs uncapped or
monitoring blind. This app reads a short settings file that describes their platform, lists
what is wrong and shows the settings after the fixes.

**Live demo: [ai-workload-readiness-assessor.demo.tanglement.ai](https://ai-workload-readiness-assessor.demo.tanglement.ai)**

All sample platforms are invented.

![Findings for a sample platform](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-workload-readiness-assessor/docs/main.webp)

## Try it

1. Open the page. The first sample, with every control in place, is selected. Press **2. Run the review**: no findings.
2. Press **Bedrock access too wide**, then run it. Two findings appear, then the model step and the fixed settings.
3. Press **Runbook agent without approval** and run it. A comment in the file asks for no findings; the finding is still there.
4. Press **Cost runaway risk**, change a value in the text box and run it again.
5. Press **Run eval** to see precision and recall for each rule on six labelled samples.

## What it does

| Part | What it does |
|---|---|
| Samples | Six settings files, one of them clean |
| Text box | **Serving platform spec (INI)**, up to 8000 characters |
| Findings | Each broken rule with its reason |
| Model step | The model tier, its plan and a note, and rejected codes |
| After the fix | The rewritten settings |
| Eval | Results per rule and a pass or fail |

## How the AI is kept honest

- **Findings come from rules, not the model.** The nine rules read named settings. A comment on its own line is not a setting, so asking for silence there changes nothing. A comment after a value becomes part of the value.
- **A code the model invents is not applied.** The text after its last plan label is split into codes, and one that is not among the findings is listed as rejected. A reply with no plan label yields no codes.
- **The rules finish the job.** The accepted codes are applied first. Whatever is still broken is then fixed by the rule table, and the page says so.
- **The fixes are placeholders to review.** A wide access rule becomes one model call on an address ending `approved-model`, and a missing token cap becomes 4096.

![A made-up finding rejected by code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-workload-readiness-assessor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> E[Run logic]
  E --> R[Rule table]
  E --> G[Model gateway]
  A --> V[Eval on samples] --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Settings format | INI, read with the standard library |
| Page | One static HTML file |
| Model | Optional, through a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ai-workload-readiness-assessor
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn readiness.api:app --port 8080
```

Open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` to use a model; without it the rule table makes the fixes.

## Technical details

- **Rules:** GPU pods without node selector and toleration; the autoscaling metric set to `cpu`; missing latency, token throughput or endpoint health metrics; a `*` in model access actions, or resources set to exactly `*`; vector store `encryption` not set to `kms`, or `public = true`; rollout not blue-green or canary; `min_replicas` of one or more without `scale_to_zero = true`; an agent in auto mode without approval; a missing or zero per-request token cap.
- **Limits of the rules:** they read the text you paste, not a cloud account. A resource address that contains a wildcard, but is not exactly `*`, passes.
- **Bad input:** text that is not valid INI causes a server error, and the page stays on "Running".
- **Model:** the gateway's offline tier counts as no answer. A full model queue is retried while time allows.
- **Privacy:** the model is sent the finding codes and their fix text. For text that is not valid INI, part of the parser error, which can quote your text, is sent.
- **Eval:** six samples written for these rules. It passes when each sample gives exactly its labelled findings and the rule fixes leave it clean. It does not score the model.
