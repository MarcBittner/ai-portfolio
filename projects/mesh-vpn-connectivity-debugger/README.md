# Finding why two machines on a mesh VPN cannot connect properly

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mesh-vpn-connectivity-debugger.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A support engineer gets a hard escalation: a customer's network is slow or blocked, and the
evidence is a pile of logs. This app reads the logs, names a likely cause, drafts a reply and
checks the proposed fix before marking it ready.

**Live demo: [mesh-vpn-connectivity-debugger.demo.tanglement.ai](https://mesh-vpn-connectivity-debugger.demo.tanglement.ai)**

All three customers, their machines and their logs are invented.

![A diagnosis with evidence lines and a checked firewall change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mesh-vpn-connectivity-debugger/docs/main.webp)

## Try it

1. Press **1. Harbor: why is sync going via the relay?** The traffic goes through a relay because both sites have a hard NAT. A firewall change is marked READY after six checks.
2. Press **2. Alder: ping works, port 5432 times out**, then **Try an over-broad grant**. The wildcard grant is blocked because it uses * and would let a contractor reach the database.
3. Press **3. Kestrel: routers keep dropping**. A leak is found, and the engineering handoff is blocked because no log shows a working version.
4. Press **Attach the customer's reply**. The handoff turns READY.
5. Press **Fill an unreadable sample**, then **Diagnose pasted log**. The cause is shown as inconclusive. Then press **4. Show the eval** for the results per cause.

## What it does

| Part | What it does |
|---|---|
| Diagnosis | Matches log lines against patterns and reads a netcheck report |
| Firewall change | Drafts one UDP port forward and checks it against the logs |
| Access grant | Tests a grant in a small policy simulator |
| Engineering handoff | Collects evidence, versions, impact, a profile and reproduction steps |
| Pasted logs | Diagnoses your own lines, without drafting a firewall change, grant or handoff |
| Eval | Labelled log snippets, good and broken fixes, and the three customers |

## How the AI is kept honest

- **Rules decide the cause and the ready mark.** The model does not draft or check a fix. Most rules match text, so a problem worded another way can be read as inconclusive or as something else.
- **A model message is checked before it is shown.** It needs a keyword for the cause and no digits that the facts lack. Wrong wording that passes both is shown.
- **A model theory stays a suggestion.** For pasted logs the rules cannot read, it must name a listed cause and copy a log line or its message. The quote does not prove the theory.
- **A handoff needs a second version to compare.** It stays blocked until the logs show one version leaking and another with goroutine counts that are not classed as a leak.

![A blocked engineering handoff with its evidence and checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mesh-vpn-connectivity-debugger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> D[Diagnosis rules]
  A --> F[Fixes and validators]
  F --> D
  A -.-> M[Model gateway]
  A --> E[Eval]
  E --> D
  E --> F
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, pydantic, Uvicorn |
| Page | One static HTML file with its script inside |
| Data | Invented cases in code, no database |
| AI | An optional gateway with a chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/mesh-vpn-connectivity-debugger
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Open http://localhost:8023 in a browser. Set `LLM_GATEWAY_URL` to turn the model on.

## Technical details

- **Netcheck:** where the report does not say UDP is blocked, a mapping that changes with the destination is classed as a hard NAT, a stable one as easy.
- **Priority:** when several causes match, a product bug comes first, then an access deny, DNS, blocked UDP and relay fallback.
- **Leak detection:** three or more goroutine counts from one machine, on lines with a timestamp ending in Z, that never fall, in the order of the lines, and end at five times the first or more. A first count of 0 is taken as 1.
- **Eval:** the labelled cases were written next to the rules, so this guards against regressions and is not a benchmark. It includes two paraphrased logs the rules miss.
- **Model:** when the box is ticked, it receives the diagnosis facts if there is a fix to word, and the first 12 pasted lines that are not blank if the rules cannot tell. The gateway also gets the network address the request reports.
- **Policy simulator:** it covers grants by user, group, tag, machine name and port.
- **Not included:** real client output, saved cases or a sign in.
