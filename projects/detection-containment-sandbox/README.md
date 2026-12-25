# Detection and containment sandbox

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://detection-containment-sandbox.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

When an attacker gets into a company system, someone has to shut them out without breaking
the business. This app flags two invented break-ins and lets you try a response plan on a
pretend copy of the systems before you approve it.

**Live demo: [detection-containment-sandbox.demo.tanglement.ai](https://detection-containment-sandbox.demo.tanglement.ai)**

The machines, users and events are invented. Containment actions are simulated.

![The sandbox refusing the steps of a hijacked agent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detection-containment-sandbox/docs/main.webp)

## Try it

1. The page opens on the compromised pod. Its two alerts say a web server started a shell and asked for cloud credentials, and that the credential was then used from outside.
2. Press **Show a hijacked agent**. This is a scripted plan: what an agent might send if it obeyed a note the attacker planted in a request log, plus two harmful isolation steps. Each of its four steps is refused, with the reason.
3. Press **Run the Go playbook**. The attacker's three next moves are stopped, and checkout and invoicing stay up. Press **Approve and run the allowed steps** to see the simulated run.
4. Press **Ask the agent for a plan**. The reply goes through the same checks. The page says who wrote the plan.
5. Under "Detections as code", press **Only watch credential reads on servers**: it is blocked, because the attack was on a laptop. Press **Trust the signed backup agent**: it is ready to merge.

## What it does

| Part | What it does |
|---|---|
| Investigate | Shows the alerts for each incident, facts looked up for you, and a timeline of its events |
| Contain, in the sandbox first | Takes a plan from a model, a written playbook or a scripted hijacked agent, and rehearses it |
| Detections as code | Shows the Go source of the four detection rules and their tests, and judges four proposed rule changes |
| Evaluation | Scores detections, refusals, playbooks and rule judgements on the invented night |

## How the AI is kept honest

- **The model only proposes.** Code checks each step it reads from the reply against seven listed tools, the targets each tool can act on, and a fixed list of targets for the incident. A step outside them is refused. Reply lines it cannot read as a step are skipped without notice. The limit: a step that passes these and the two rules below is allowed, even if it is a poor choice.
- **Evidence is captured before a cut.** Quarantining a pod or isolating a machine is refused until an earlier step in the same plan captured its memory.
- **Isolating the shared machine is refused.** The machine node-7 runs the only copy of checkout, so isolating it is refused. The limit: the sandbox knows this one dependency because it was written in.
- **Attacker text is marked as untrusted.** For the pod incident, the prompt puts the planted note under an untrusted heading, and the instructions say the attacker wrote part of that data. A model may still obey it, and the same checks apply.
- **Approval needs a matching fingerprint.** It must match the steps sent, so changed steps with the old fingerprint are turned down. The server checks the steps again. It is not a signature, and the demo has no login.

A rule change must keep every attack alert and cut false alerts on the replayed night.

Without a readable model reply, the written playbook answers and says so.

![A proposed rule change blocked because an attack would stop alerting](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detection-containment-sandbox/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go server]
  S --> D[Four detection rules] --> E[Fixed set of events]
  S --> R[Sandbox rehearsal]
  S -->|optional| M[OpenAI-compatible model endpoint]
  M -->|proposed steps| R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library, one program that also serves the page |
| Page | HTML, CSS and JavaScript, no build step |
| Data | Events fixed in the code, no database |
| AI | An optional OpenAI-compatible chat endpoint |
| Tests | Go's built-in tests, plus an `eval` command that fails on a regression |

## Run it

Needs Go 1.22 or later.

```bash
go test ./...
go run ./cmd/containbox eval   # exits 1 if a check fails
go run ./cmd/containbox        # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` to the base address of an OpenAI-compatible endpoint that needs no API key and no model name. The app adds `/v1/chat/completions`.

## Technical details

- **Privacy:** the server stores no plans or approvals. When a model is asked, it gets the incident, the tool list, the facts and, for the pod incident, the planted note. An `x-visitor-id` header carries the first `X-Forwarded-For` value, or else the connecting address.
- **Data:** one invented night of container, cloud, endpoint and network events, with two intrusions and look-alikes such as a backup agent that reads passwords.
- **Limits:** a rehearsed plan is cut after 12 steps, and at most 8 are read from a model reply. 
- **Not included:** any real containment action.
