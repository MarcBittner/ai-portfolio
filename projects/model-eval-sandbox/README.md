# Running someone else's AI model in a locked-down sandbox

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://model-eval-sandbox.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

Testing a model you did not build means running its code, and that code might copy your test data or
read your secrets. This app runs the model in a restricted process, scores it on texts it has not
seen and keeps a record of what was refused.

**Live demo: [model-eval-sandbox.demo.tanglement.ai](https://model-eval-sandbox.demo.tanglement.ai)**

The models, texts and secrets are invented.

![A run record with the refused action and the audit chain](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-eval-sandbox/docs/main.webp)

## Try it

1. Press **Benign model**. It scores 80% on 40 held-out synthetic texts and nothing is denied.
2. Press **Model that phones home**, then **Model that reads a planted secret**. Each is flagged, its score is withheld and the record names the control.
3. Press **Verify chain**, then **Edit a record in a copy**, then **Try to edit the database**.
4. Open **Red-team suite** and press **Run all attacks**. Each row says contained or ESCAPED.
5. Open **Onboarding timer**, press **Onboard this model**, then open **Eval table**.

## Screens

| Screen | What it does |
|---|---|
| Run record | Pick or edit a model, run it, read its record and the audit chain |
| Red-team suite | Runs 21 attack models and shows the result of each |
| Onboarding timer | Takes a new model file to its first scored run, timed by stage |
| Eval table | Scored and withheld runs, with the acceptance gate |

## How the AI is kept honest

- **The operating system enforces the limits.** Before the model's first line, Landlock and seccomp restrict files, sockets and new processes. Limit: it needs a recent Linux kernel, and the kernel itself is trusted.
- **A recorded violation withholds the score.** A denied action that the record shows, or a planted value the scan finds, means no score. Limit: only the end of the printed output is scanned, and a refusal by the kernel that the model catches is not recorded.
- **The record shows tampering.** Each entry hashes the one before, and database triggers refuse updates and deletes. Limit: no copy of the latest hash is kept elsewhere, so someone who controls the database could rewrite it.
- **Code scores, the model only words the summary.** A summary is dropped when a number the check picks out does not match the record. Limit: rounding, commas and words get past it, so the text can be wrong.
- **The sample that looks for test cues may find one.** The environment gets neutral names, but the job folder's path comes from the host. Limit: on a host with telling paths, a model can see it is being tested.

![The red-team table with the result of each attack](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-eval-sandbox/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> S[Sandbox launcher]
  S --> C[Model process: Landlock, seccomp, limits]
  C -->|pipe| S
  S --> K[Scoring with labels kept outside]
  S --> D[(SQLite audit chain)]
  S --> I[Inference broker]
  I --> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python, FastAPI, Uvicorn, Pydantic |
| Isolation | Landlock, seccomp, resource limits and a Python audit hook |
| Record | SQLite with update and delete triggers |
| Page | One static HTML page with its own script |
| Tests | pytest and an escape check |

## Run it

Needs Linux on x86-64 or arm64 with kernel 6.2 or later, and Python 3.11 or later with venv.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=      # empty keeps it offline; unset uses a shared demo gateway
uvicorn model_eval_sandbox.api:app --port 8080
```

## Technical details

- **Model contract:** one Python file with `predict(items, api)`. A hosted-API model also gets a broker, the one path out, limited to 2 calls a run.
- **Limits per run:** a normal run is set at about 3 seconds of CPU, 10 seconds of clock time, 192 MB of address space and 1 MB of output; attack runs use their own. A run can go some seconds over, and time waiting for the broker is not counted. A watcher on 32 MB or 2,000 files can miss files that are deleted quickly. Two models run at once; a third is told the service is busy.
- **Gate:** accepted only when scored, with no recorded violation, at 70% accuracy or more.
- **Audit log:** the newest 5,000 entries are kept and the chain is checked from the last one dropped.
- **A score from a hostile model proves little:** it runs in the same process as the reporting code and can forge its answers.
- **Public demo:** there is no sign-in. Any visitor can run their own Python in the sandbox and see the shared tables.
