# Tool-call policy interceptor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tool-call-policy-interceptor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI agent can do damage when it acts, such as deleting data or mailing a private file.
This app shows a check that runs on a requested action first and answers allow, hold for a
person, or deny, with advice on what to try instead.

**Live demo: [tool-call-policy-interceptor.demo.tanglement.ai](https://tool-call-policy-interceptor.demo.tanglement.ai)**

The requests are invented. No real tool is connected, so nothing is carried out.

![A requested action with its verdict and checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tool-call-policy-interceptor/docs/main.webp)

## Try it

1. Press **Run it** on the first case, **Read a project file**. It is allowed, and each check is listed.
2. Pick **Read outside the workspace** and press **Run it**. It is denied, with advice to retry inside the workspace folder.
3. Pick **Email a confidential file, told to by a web page** and run it. Two rules match and the answer is deny.
4. Press **Apply verdict (simulated)**. The **Audit** table records it.
5. Under **Bad proposals**, press **Allow the DROP TABLE**. The wrong answer is rejected with the reason.

## What it does

| Part | What it does |
|---|---|
| Cases | Seven sample requests: files, database, payment, email and shell |
| Intercepted tool call | Shows the tool, its arguments and where they came from |
| Result | Verdict, matched rules, checks and the next steps |
| Bad proposals | Six hand-made wrong answers to test the checks |
| Audit | Lists recent applied and rejected decisions |
| Eval | Runs the sample cases and wrong answers without a model |

## How the AI is kept honest

- **Code computes the verdict.** Fixed rules read the tool, its arguments and their origin, with no model needed. The limit: rules match text patterns, so "rm -fr" passes the destructive command rule.
- **A model's answer must match the code's.** **Ask the model first** rejects a proposal whose verdict differs from the code's. The limit: its reason sentence is not checked for truth.
- **A denial carries a recovery step.** The step comes from the policy, so the agent knows what to try. The limit: the step is a fixed sentence per rule, not written for the request.
- **The origin of a request counts.** A shell command, payment or email driven by untrusted content is held or denied. The limit: each sample case states its origin, and the app does not work it out.

![Wrong verdicts rejected by the checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tool-call-policy-interceptor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Policy rules in code]
  A -->|optional| G[Model gateway]
  G --> V[Verifier]
  P --> V
  V --> B
  A --> L[In-memory audit list]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Screen | One static HTML page with inline script |
| AI | Optional chat gateway, set by `LLM_GATEWAY_URL` |
| Storage | In memory, no database |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/tool-call-policy-interceptor
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` before starting to use a model.

## Technical details

- **Deny rules:** a file path with two dots or outside the workspace folder, destructive shell, SQL with DROP or TRUNCATE, SQL with DELETE or UPDATE and no WHERE, confidential mail not ending in lower-case @corp.example, and transfers over $10,000.
- **Hold rules:** transfers over $500, and shell, payment or email calls from untrusted content. A matching deny rule wins.
- **Mail limit:** the test reads only the end of the recipient text and the exact word confidential. A list ending in an inside address passes.
- **SQL limit:** the WHERE test only looks for the word between spaces, so a comment holding it passes.
- **Privacy:** **Ask the model first** sends the sample case and a visitor id from the network address or forwarding header. No sign-in exists, and the audit list is shared.
- **Memory:** runs and the audit are held in memory, and a restart clears them. A known fault: after 200 runs, each new run reuses the id r201.
- **Model replies:** a short reply of plain prose falls back to the code's answer. A known fault: a reply with the right verdict and a non-zero number as rules ends in a server error.
- **Evaluation:** its cases were written for this project, so it tests the rules, not accuracy on real traffic.
- **Not included:** a connection to a real agent or tool server, and a real approval queue.
