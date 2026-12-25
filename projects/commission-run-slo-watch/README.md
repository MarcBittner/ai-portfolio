# Commission run watch: will the payouts reach payroll in time?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://commission-run-slo-watch.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A commission platform runs a nightly job per customer: it works out what each sales rep
earned and sends that file to the customer's payroll before a cutoff. Nobody is awake when
a job fails to start or goes quiet. This app reads a job log and says what to do
about it.

**Live demo: [commission-run-slo-watch.demo.tanglement.ai](https://commission-run-slo-watch.demo.tanglement.ai)**

All customers, reps and logs are invented. Sending an alert is simulated.

![A job log and the alert the app proposes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commission-run-slo-watch/docs/main.webp)

## Try it

1. The page opens on **The job never started**. Press **Run it**. It proposes paging on-call, 18 minutes after the scheduled start, with the checks it ran.
2. Press **Send alert (simulated)**. The decision appears in the audit table. Nothing is sent.
3. Press **On track, nobody needs to know**, then **Run it**. The page says **No change proposed** and gives the reason.
4. Under **Bad proposals**, press **Cites a heartbeat that does not exist**. It is rejected, with the event ids the log has.
5. Go back to the first case and press **Ask the model first**. It can take a while.

## What it does

| Part | What it does |
|---|---|
| Cases | Ten job logs, each with its customer, cutoff and current time |
| Run it | Applies the alert rules and shows a proposal with its checks and next steps, or why there is none |
| Ask the model first | For a case that needs an alert, has a language model propose it, then runs the same checks |
| Audit | Lists the latest approve and reject decisions |
| Bad proposals | Nine hand-made wrong answers to try against the checks |
| Eval | Shows pass or fail for the cases and bad proposals |

## How the AI is kept honest

- **Code works out the alert from the log.** Rules cover a job that has not started, a silent stage, a projected late finish, a failed stage, a refused payroll file and a late landing. The limits are fixed: 15 minutes to start, 20 minutes of silence, and typical stage times for the projection.
- **A model proposal has to match that answer.** The action, stage, number and cited events are compared with what code derived. The wording of its summary sentence is not compared with the log, so it can be wrong.
- **A rejected proposal gives way to the code's answer.** The page shows the reason. The same happens when the reply is text with no JSON object, the gateway cannot be reached, or the gateway has just its canned reply. Some malformed replies make the request fail instead, such as an evidence list that holds objects.
- **A quiet case does not reach the model.** When the rules find nothing to alert, the app answers without calling it. A wrong rule would go unquestioned there.

Release check: a log line gives the share of reps whose payouts changed in a staging replay; more than 2.0% blocks the release. The app runs no replay.

![The page after running a case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commission-run-slo-watch/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  L[Sample job logs] --> R[Alert rules]
  A --> R
  A -->|Ask the model first| G[Model gateway]
  G --> V[Checks against the log]
  R --> V
  V --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, served by Uvicorn |
| Page | One plain HTML file with its own script |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL` |
| Data | Ten hand-written job logs, state in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The model is optional: without `LLM_GATEWAY_URL` the app shows the code's answer. The request sends no API key.

```bash
cd projects/commission-run-slo-watch
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Rules and checks:** in `src/gate/domain.py`. With a progress heartbeat, a projected finish is the stage start, plus the time up to that heartbeat divided by progress, plus the typical time of the later stages. Without one, the current stage gets its typical time.
- **Eval:** `python -m gate.evaluate` runs the cases and bad proposals. The rules and the checks share one derivation, so it shows that the listed mistakes are caught, not that the rules are right.
- **Privacy:** there is no sign-in, and the audit table is shared by visitors. When the model is asked, the first forwarded address in the request, or else the connecting address, is sent to the gateway as a visitor id.
- **State:** runs and audit entries are in memory and are lost on restart. The server keeps up to 200 runs. Past that, run ids repeat, so an approval can be recorded against a newer run.
- **Not included:** no queue, CRM or payroll calls, and no alert leaves the app.
