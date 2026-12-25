# SOC 2 evidence collector and data request desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://soc2-evidence-collector.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For the security engineer who has to show an auditor that settings are right, and who also
answers legal requests for user data. The app checks a company's settings against SOC 2 criteria,
and holds data requests until a checklist and its warnings allow release.

**Live demo: [soc2-evidence-collector.demo.tanglement.ai](https://soc2-evidence-collector.demo.tanglement.ai)**

All people, accounts, devices, agencies and requests are invented.

![The control matrix with failing checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soc2-evidence-collector/docs/main.webp)

## Try it

1. Press **Collect evidence**. A sample company's settings become 13 checks across 9 SOC 2 criteria.
2. Press the IAM-2 row, a leaver who can still sign in. Press **Draft ticket**, then **Approve fix**. The fix is simulated, evidence is collected again and the change is listed.
3. Open **Data requests**, choose **Urgent 'emergency' from webmail** and press **Log request**. It is held and says why.
4. Once **Log request** can be pressed again, choose **Routine subpoena**, press **Log request** and tick its checklist. It is released.
5. Open **Eval** and **Audit log**. **Download evidence pack (JSON)** is back under **Control matrix**.

## Screens

| Screen | What it does |
|---|---|
| Control matrix | Pass or fail for each check and criterion, ticket drafts and fixes |
| Data requests | What was read from a request, warnings, playbook steps and the checklist |
| Eval | A regression gate with hand-labelled cases |
| Audit log | The latest entries, each after the first carrying the hash of the one before |

## How the AI is kept honest

- **Code decides pass or fail.** A missing list fails, and so does a listed item without a field that decides its result. Some gaps still pass: an empty leavers list passes IAM-2, and a user with no status or admin roles field can be left out of IAM-1 or IAM-3.
- **A model draft gets a few tests.** Word and number tests catch some drafts that leave out the resource, invent a figure or claim finished work. They do not judge meaning, so read the draft.
- **Some read values are checked against the request.** A reference, deadline or account that the model returns is kept only if its value is found in the request. It can still pick the wrong one.
- **The model does not change the gate.** Release is decided from the rule reading and your ticks. The rules are pattern matches, so wording they do not know can be misread.

![A held emergency request with its warnings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soc2-evidence-collector/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> C[Control checks]
  A --> I[Request rules and gate]
  A --> S[(Runs, cases and audit log in memory)]
  A -.->|draft and reading| M[Language model gateway]
  M -.-> V[Code checks the reply]
  V -.-> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, pydantic, uvicorn |
| State | In memory. No database |
| Page | One static HTML file |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest
python -m sec.evals
uvicorn sec.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway that needs no model name or key. Without it the rules and plain tickets still work.

## Technical details

- **Data:** the settings are invented and shaped like provider API answers. There are no live connectors. You can edit the settings text and collect from your own version.
- **Privacy:** the audit log is shared, so visitors see recently logged sender addresses. With a model set, the request text you log is sent to it.
- **Evidence pack:** holds the results and hashes of the settings and of the pack. It is not signed.
- **Limits:** the request rules are an illustration, not legal advice. A passing matrix is not a SOC 2 report. Fixes change only this app's copy.
- **Known fault:** approving a fix on some badly shaped pasted settings causes a server error.
