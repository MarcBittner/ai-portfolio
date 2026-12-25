# What the public can see of your domain

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://attack-surface.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A company's web addresses show up in public certificate records, including ones meant to stay
quiet, such as an admin or test server. This app looks those names up, flags the risky ones and
links each to the security audit rules it touches.

**Live demo: [attack-surface.demo.tanglement.ai](https://attack-surface.demo.tanglement.ai)**

The sample company and its hosts are invented. A scan from the page reads real public records.

![The page after a scan of a domain](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/attack-surface/docs/main.webp)

## Try it

1. Open the live demo. On a first visit it starts a scan of a preset public domain on its own.
2. Type a domain you own in the box and press **Run scan**. Three cards count the names found.
3. Read **Passively-observable exposure**. A flagged name comes with a reason, a fix and audit rule ids.
4. Open `/report/diff` on the same address. It shows the sample company going from 57 (grade D) to 77 (grade B) once its two critical findings are fixed.

## What it does

| Part | Where | What it does |
|---|---|---|
| Live scan | Page and API | Reads certificate records and grades what the names give away |
| Findings by severity | Command line and API | Full report on the sample company, from its described services |
| Control coverage | Command line and API | Which SOC 2 and ISO 27001 controls fail; the API also lists those that pass |
| Remediation diff | Command line and API | The sample company before and after two fixes |
| Executive risk narrative | Command line and API | A short summary and fix steps for the sample company |

The page offers the live scan only.

## How the AI is kept honest

- **Findings and scores come from fixed rules.** A model is asked for the summary text and nothing else. Fix steps come from a fixed table. Limit: live rules do not test whether a host is reachable.
- **A provider's summary is kept only if its numbers come from the facts.** It must contain the score and no other run of digits that the facts lack; otherwise a template summary replaces it. Limit: words are not checked, and text a caller sends as `client_narrative` skips this check and can fail the request if badly shaped.
- **The narrative endpoints report on the sample company.** A domain you scan is not passed to them. Limit: a caller can choose the routing mode on each request, and with provider keys set this can cost money.
- **A live scan sends its requests to certificate record services, not to your hosts.** The code calls at most two public search services. Limit: each service called learns the domain you typed.

![Observations from public certificate records](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/attack-surface/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Two certificate record services]
  A --> R[Rules and audit rule map]
  A --> S[Sample company data]
  A -.optional.-> M[Model provider for the summary]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Server | FastAPI, Uvicorn |
| Request checks | Pydantic |
| Page | one static HTML file with inline script |
| Model, optional | Anthropic, OpenAI, Ollama, OpenRouter or a gateway you set, called with `urllib` |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. A live scan also needs internet access. No model key is needed.

```bash
cd projects/attack-surface
./run.sh setup
./run.sh demo      # sample company report in the terminal
./run.sh test
./run.sh serve     # http://127.0.0.1:8015
```

## Technical details

- **Privacy:** the domain goes to a certificate record service, and to a second one if needed. The page also fetches a list of other demos from a public file server, and looks for Ollama on your own machine.
- **A failed lookup looks clean.** If the services refuse the connection or return no names, the page shows 100 out of 100, grade A, with the error in the table. Treat that as no result. A broken reply can fail the request.
- **Live grades are narrow.** Live findings are low or medium only, so a completed scan does not score below 85. An error reply can show as 0.
- **Name matching is loose.** A look-alike domain that ends with the same letters, on the same certificate, is counted too. API callers should send the domain in lower case.
- **Limits:** at most 500 names are kept. A surface of 40 names or more adds its own finding.
- **Data:** the sample company has 8 services on invented hosts under a reserved test domain.
- **Tests:** 65 pass offline. 14 more run only against a running server.
- **Not included:** port scans or other probing, user accounts, rate limits, stored results.
