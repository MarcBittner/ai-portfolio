# Security paperwork from cloud findings

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ato-evidence-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Before a government system may run, someone has to show that its security controls are in place,
often in long documents that go out of date. This app reads cloud security findings and builds
the list of weaknesses, the plan statements and a pass or fail for a change.

**Live demo: [ato-evidence-pipeline-demo.tanglement.dev](https://ato-evidence-pipeline-demo.tanglement.dev)**

The cloud account, its findings and the wording of the controls are invented.

![A scan that fails the gate, listing each failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ato-evidence-pipeline/docs/main.webp)

## Try it

1. Keep **Claims portal account, as found** selected and press **Run the scan**. The dark panel shows 13 failed checks, "gate: FAILED" and "exit code 1".
2. Press **POA&M**, the list of open weaknesses. Each failure has a control, severity, owner, due date and milestones. **Download CSV** opens it as CSV text.
3. Press **SSP statements**, then **SC-28**, then **Reword with model**. With no model set up it says "Model draft not used" and keeps the plain statement.
4. Press **Pipeline gate**, choose **Pull request: Terraform plan for a reporting service** and press **Run the scan**: three findings block. Then choose **Claims portal account, after the sprint** and scan again: it passes.
5. Press **Controls and readiness** for each control's status, then **Test the checks**.

## Screens

| Screen | What it does |
|---|---|
| Pipeline gate | Prints the scan as a build step might, with a pass or fail and exit code |
| POA&M | Lists open weaknesses with owners, due dates and milestones, with a CSV view |
| SSP statements | A plain statement for each control, which a model may reword |
| Controls and readiness | Status of each control and whether the package is ready to submit |
| Test the checks | Tries each check on a good input, a bad input and a missing field |

## How the AI is kept honest

- **Code decides the status.** Plain rules set whether a check passes, what blocks and when each item is due: 30 days for high severity, 90 for moderate. A missing field fails. Limit: a resource that is absent from the export is not checked.
- **High-severity failures block.** Limit: moderate ones let the gate pass. The app shows the exit code; it does not itself stop a build.
- **A model draft is checked before it is shown.** Its text has to contain the control id and the status, name each failing resource and avoid words such as "all" and "compliant". Limit: this is not a fact check. "Not implemented" contains "implemented", so it passes for an implemented control.
- **The page reports readiness, not authorization.** Its note says that only an authorizing official grants one. Limit: the reading rests on 15 checks over invented exports.

![The list of open weaknesses with due dates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ato-evidence-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[Three sample snapshots] --> E[Rules: checks, gate, weakness list]
  A --> E
  E --> R[(Runs in memory)]
  A -->|optional| G[LLM gateway]
  G --> V[Draft checker]
  V --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | one static HTML file with an inline script |
| Model | optional, reached through `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ato-evidence-pipeline
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn atoep.api:app --port 8080
```

Then open port 8080 on your machine. To try a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` without a key.

## Technical details

- **Access:** there is no login.
- **Model call:** the request carries the control's facts and the run id, and no key. A reply of the wrong shape leaves the job unfinished, and the page gives up after about four minutes.
- **State:** the last 200 runs are kept in memory and lost on restart.
- **Data:** three fixed snapshots. The control texts are short paraphrases, not an official mapping.
- **Privacy input:** the API's plan document also lists stores marked as holding personal data.
- **Not included:** a live cloud connection, your own upload, a command-line gate, user accounts.
