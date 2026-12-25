# Booking Change Safety Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://booking-change-safety-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Patients cannot book and something just shipped. Should anyone be woken, which change did
it, and should the rollout stop? This app answers from the numbers and drafts the incident
review.

**Live demo: [booking-change-safety-gate.demo.tanglement.ai](https://booking-change-safety-gate.demo.tanglement.ai)**

The service, its traffic and its change history are invented.

![The incident desk with a bad canary analysed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/booking-change-safety-gate/docs/main.webp)

## Try it

1. Press **1. Bad booking canary: page and roll back**. The fast rule fires on both windows, and the deploy of the new image is blamed. The other changes each show why not.
2. Press **2. Approve the rollback**. A simulated result and an audit line appear.
3. Press **3. Patching blip: no page**. The short windows are over their limits and the long ones are not.
4. Press **4. Edge config leak: a ticket, not a page**. An edge config merge from 36 hours earlier is blamed. A later deploy is not, since it came after the errors began.
5. Press **5. Write the review**. A label says whether a model or the template wrote it.

## Screens

| Screen | What it does |
|---|---|
| Incident desk | Charts, alert rules, ranked changes, rollout gate, proposed action and review |
| Eval | Scores the rules on 19 generated cases with known answers |

## How the AI is kept honest

- **Rules decide, and the model writes only the review.** Alert, blame and rollout verdict come from fixed code. Limit: the model's sentences can still be wrong in words.
- **A paging alert needs both windows.** A rule needs a long and a short window to be high at once. Limit: the limits are fixed in code, and a sharp enough short spike still pages.
- **A change after the detected start of errors is not blamed.** Changes are scored by time, service, scope and kind, and the top one needs about 0.60. Limit: there is a one-minute margin, the start can be detected late, and an unrecorded change is invisible.
- **A draft with an unfamiliar number is thrown away.** Numbers written in the digits 0 to 9, and citations like [E1], are looked up in the computed facts; a miss shows the template with the reason. Limit: numbers in words or other digit characters pass, and so can some made of known parts.
- **Approving runs no command.** The server records an audit line and records a simulated result. Limit: there is no sign-in, so any visitor can approve.

![The table of changes with the blamed one and the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/booking-change-safety-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go HTTP server]
  S --> T[Generated traffic and change history]
  T --> R[Burn rules, onset, correlation, rollout gate]
  R --> F[Facts]
  F --> M[Model gateway, optional]
  M --> V[Number and citation check]
  R --> A[Approval and audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | one embedded HTML file with inline scripts and SVG charts |
| Data | generated in memory from fixed seeds |
| Model | gateway answering `/v1/chat/completions` without a key; template without one |
| Tests | Go tests and an eval command |

## Run it

Needs Go 1.22 or later, and a C compiler for the race detector used by the tests.

```bash
cd projects/booking-change-safety-gate
./run.sh test
./run.sh eval     # prints per-class scores, exits 1 if the gate fails
./run.sh serve    # port 8080 unless PORT is set
```

Set `LLM_GATEWAY_URL` to get model-written reviews.

## Technical details

- **Alert rules:** three pairs of long and short windows, for a 99.9% target.
- **Rollout gate:** canary against baseline errors over 14 minutes. Rollback is proposed only when the alert pages.
- **Full rollout:** one case for it, `full-rollout-migration`, has no button and is reached through the API and the Eval tab.
- **Model calls:** the computed facts, a fixed instruction and a visitor id go to the gateway. At start the server asks for the reviews ahead of time and keeps model answers in memory.
- **Eval:** the gate fails on a wrong severity, cause or verdict, or a blamed decoy. The cases and the rules were written together, so a full score shows the rules do as written and nothing about real traffic.
- **Not included:** real monitoring data, a real rollout tool, user accounts.
