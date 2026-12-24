# Host sensor alerts to a triaged inbox

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://host-sensor-triage-inbox.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that runs servers gets a stream of low-level events: a program started, a
connection opened, a kernel module loaded. This app turns one group of those events into a
single inbox item with a severity, an owning team and next steps.

**Live demo: [host-sensor-triage-inbox.demo.tanglement.ai](https://host-sensor-triage-inbox.demo.tanglement.ai)**

All hosts, events and teams are invented, and routing is simulated.

![A group of sensor events and the inbox item built from it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/host-sensor-triage-inbox/docs/main.webp)

## Try it

1. Pick **A shell inside the VM jailer** and press **Run it**. You get severity p1, the virtualization security team, the checks that passed and the steps.
2. Press **Route it (simulated)**. This records a simulated approval.
3. Pick **Download, then call out** and press **Run it**. The item names both workers.
4. Pick **Lone exec on an old kernel** and press **Run it**. You get a p3 ticket and a coverage ticket, because that kernel has no connect probe.
5. Press **Call the jailer shell p3** under **Bad proposals**. It is rejected with the reason.

## What it does

| Part | What it does |
|---|---|
| Cases | Five invented groups of events |
| Run it | Builds the item in code from the detection rules and host list |
| Ask the model first | A model proposes the item, then code checks it |
| Bad proposals | Five hand-written wrong items you can send to the checker |
| Audit | Recorded decisions with their times |
| Eval (offline, reproducible) | Runs the five cases and five wrong items and shows each result |

A group where no rule fires, such as **Only heartbeats**, gets "No change proposed" and the model is not asked.

## How the AI is kept honest

- **Code works out the answer a second time.** A model proposal is used only if its severity, cited events, hosts, owner and action match what the rules and the host list give. The model's summary must be text and is only checked for length, so its wording can still be wrong.
- **Cited events must be the ones that fired the rule.** An event id from outside the group is rejected, and so is an extra or missing id. This checks ids, not what the summary says about them.
- **A missing sensor is written down.** When a rule fires and a host in the group runs a kernel without the connect probe, the item gets a coverage ticket. Other probes are not reported, and a group with no rule hit reports no gap.

When **Ask the model first** gets a proposal that fails a check, or a plain text reply, the page says why and shows the rule-built item.

![A wrong proposal rejected with the check that failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/host-sensor-triage-inbox/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Web page] --> A[FastAPI service]
  A --> R[Detection rules and host list]
  A -.optional.-> M[Model gateway]
  M --> V[Verifier]
  R --> V
  V --> I[Inbox item and steps]
  I -->|approve or reject| L[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Service | FastAPI, served by Uvicorn |
| Page | One static HTML file with an inline script |
| Model | A chat completions gateway at `LLM_GATEWAY_URL`, called with no key and no model name |
| Tests | pytest, plus an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/host-sensor-triage-inbox
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
PYTHONPATH=src pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080 in a browser. Set `LLM_GATEWAY_URL` to make **Ask the model first** reach a model. Without it the page says no model answered, except on a group where no rule fires.

## Technical details

- **Rules:** `/bin/sh`, `/bin/bash` or `/usr/bin/dash` started by the VM jailer is p1. A program run from `/tmp`, or one that runs from or names `/dev/shm/`, is p2 when any connection in the group goes outside the allow list, and p3 otherwise. A module marked signed, loaded by the deploy agent, is noise.
- **Allow list:** matched as plain text, so an address that merely contains "10." counts as allowed.
- **Hosts:** four invented hosts, each with a role, kernel version and supported probes. In these cases the role picks the owning team.
- **Model call:** the event text, the instructions and the visitor's address are sent to the gateway. A reply labelled as the gateway's offline tier counts as no answer.
- **Wrong shapes:** a reply with no content, or a wrongly typed field such as a number for the host list, can make the request fail instead of falling back.
- **Privacy and limits:** there is no sign-in. The audit list is shared by all visitors, held in memory and lost on restart. After 200 runs, two people using it at once can approve each other's run.
- **Eval:** the cases were written for this project, so a pass says nothing about accuracy on real alerts.
- **Not included:** real sensor collection, real paging or ticket creation.
