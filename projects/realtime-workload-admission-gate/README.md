# Admission check for a real-time service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://realtime-workload-admission-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A service that handles live audio or video can fail badly if it runs in one place or has no
limits. This app holds a short description of a service against ten platform rules and says
block, review, pass or needs-info, with the reason.

**Live demo: [realtime-workload-admission-gate.demo.tanglement.ai](https://realtime-workload-admission-gate.demo.tanglement.ai)**

All data is invented.

![A service review with each rule and its evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/realtime-workload-admission-gate/docs/main.webp)

## Try it

1. Open the page. The **Healthy service** case is loaded and checked: the verdict is pass.
2. Press **Single-zone failure**. The verdict is block, and rule R2 shows the zone count.
3. Press **Two review items**. The verdict is review, for the scaling signal and the rollout style.
4. Press **Missing SLO: abstain**. The verdict is needs-info, and the missing rule is named.
5. Change a value in the Facts box and press **Run the check**. The verdict follows the new value.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Fourteen made-up services, with four shortcut buttons |
| Facts | The service facts as JSON, open to editing |
| Result | The verdict, a row for each rule with its evidence, and a built-in explanation |
| Eval | Runs the labelled cases and shows recall and precision for each verdict |

## How the AI is kept honest

- **Code decides the verdict.** The rules set it before a model is asked. The limit: the facts are taken as typed, and some broken model replies end the request with an error.
- **A missing fact gives needs-info.** When a rule's field is absent or null, the verdict is needs-info, even if another rule fails. The limit: values of the wrong type are not handled.
- **Model citations are checked.** Ids written alone in square brackets, such as [R2], are compared with the failing rules. A text reply with none, or with one that did not fail, is marked rejected and still shown. The limit: ids written another way, and the words, are not checked.
- **The model is asked about failures.** With the box ticked, it is called for block and review verdicts. For pass and needs-info the page then says it was not called.

![A rule table with the failing rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/realtime-workload-admission-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI service]
  A --> C[Rule check in Python]
  C --> S[(spec.json rules and cases)]
  A -->|box ticked, block or review| G[Model gateway]
  G --> V[Citation check] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one static HTML page |
| Rules | Plain data in spec.json |
| Model | Optional, through a chat completions endpoint |
| Tests | pytest, plus an evaluation script with a stored baseline |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/realtime-workload-admission-gate
./run.sh setup
./run.sh test
./run.sh eval
PYTHON=.venv/bin/python ./run.sh serve
```

The page is then on port 8040, unless `PORT` is set. Set `LLM_GATEWAY_URL` to the base address of a chat completions gateway that needs no model name or API key to enable the model checkbox.

## Technical details

- **Rules:** ten. At least 3 replicas, 3 zones, a disruption budget keeping 2 up, CPU and memory limits, not running as root, a signed image, secrets from an external store, scaling on latency, queue depth or sessions, a canary rollout and a p99 target of 300 ms or better.
- **Verdict order:** needs-info comes first, then block, then review, then pass.
- **Built-in explanation:** for block and review it quotes the reason and fix of the first three failing rules.
- **Privacy:** there is no login and the app has no database. A check with the box ticked, on a block or review verdict, sends the verdict and the failing rules with their values to the gateway, with the visitor address the request reports.
- **Data:** the services are invented. The app reads no cluster and blocks no deployment.
- **Tests:** unit tests, and an evaluation that fails when accuracy drops below the stored baseline. The labels were written for these rules, so the score shows the code agrees with them, not that the rules are right.
