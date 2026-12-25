# Gateway AppSec Review Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gateway-appsec-review-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

This agent reviews a small gateway that sits in front of language models. It reads the
code, sends test requests, checks suspected weaknesses again, then ranks what it
kept and writes a report with requests you can replay.

**Live demo: [gateway-appsec-review-agent.demo.tanglement.ai](https://gateway-appsec-review-agent.demo.tanglement.ai)**

The gateway is a made-up sample bundled with the app, with planted weaknesses and sample keys. Nothing real is scanned.

![A finished review, with findings ranked by score and one opened](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gateway-appsec-review-agent/docs/main.webp)

## Try it

1. Press **Review the gateway**. A trace streams and findings appear.
2. Click a verified finding. You see the evidence, the score and a fix, and, after a full run, a request to replay for behaviour findings. Press **Explain with the model** for an explanation.
3. Press **Try an out-of-scope request**. Another host, an excluded path and a file outside the sample are blocked; the model list is allowed.
4. Press **Press the kill switch mid-review**. The run stops partway.
5. Tick `skip the verifier` and press **Review the gateway** again. The three decoys now show up among the findings.

## What it does

| Part | What you get |
|---|---|
| Workers | Code rules, config checks, access tests, login tests, fuzzing, prompt injection and log checks |
| Access tests | A pytest file built from the route table and the access policy |
| Report | Findings ranked by score, in markdown |
| Eval | Found, missed and wrong findings against the planted list, four ways |

## How the AI is kept honest

- **The model only writes prose.** Findings, scores and verdicts come from code, and the model writes the summary and explanations. The limit: what an explanation says is not checked.
- **Several findings are tried again with a control.** For example, an unsigned token must be accepted and a badly signed one refused. The limit: some are only rechecked in the code, and the open-route check has no control.
- **A guard sits below the agent's tools.** It refuses other hosts, the excluded path, file reads outside the sample and requests past a budget of 200. The limit: it compares request paths as text, so `..` segments in them are not resolved.

![The blocked out-of-scope requests and the eval table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gateway-appsec-review-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> API[FastAPI app]
  API --> R[Review run]
  R --> G[Scope guard]
  G --> S[Sample gateway, in process]
  R --> W[Workers] --> V[Verifier] --> F[Findings and report]
  API -. for prose .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, one static page |
| Server | Uvicorn |
| State | In memory, with SQLite for findings |
| AI | Optional chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer, bash and git. The page is then on port 8031 unless `PORT` is set.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/gateway-appsec-review-agent
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Eval:** the offline run with default settings finds 12 of 12 planted weaknesses and reports none of the 3 decoys. Without the verifier it reports 15. The code-rule workers or the request-test workers, each on their own with the verifier, find 8.
- **What the eval shows:** the same author planted the weaknesses and wrote the agent, so it is a regression gate, not a measure on unknown code. The agent does not import the planted list.
- **Scores:** CVSS 3.1 numbers are computed in `cvss.py` from a vector written by hand for each kind of weakness.
- **Privacy:** no sign-in. The model gets finding titles and counts, or for an explanation the severity, title, location, a code line or request result and the fix. The gateway also gets your forwarded or direct address. Anyone with a run id can read or stop it while it is among the last 30.
- **Model:** with no gateway, or one that refuses the connection, template text is shown with a label. A malformed gateway address or a cut-off reply can fail the request.
- **Not included:** scanning your own code or a live host.
