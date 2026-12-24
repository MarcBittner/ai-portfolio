# Agent Mistake Release Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-mistake-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A support team at a crypto wallet uses an AI agent to answer tickets. Sometimes the agent is
wrong: it tells a user to send money again while the first transfer is still on its way. This
tool turns such a mistake into a test case, finds the step that caused it, and releases only a
fix that breaks no other test case.

**Live demo: [agent-mistake-release-gate-demo.tanglement.dev](https://agent-mistake-release-gate-demo.tanglement.dev)**

The tickets, transactions and rules are invented. The agent is simulated.

![A wrong answer about a pending transfer, with the staff note and the agent's steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-mistake-release-gate/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The run **Told to send twice** opens. Press **Write the test case**. The step table gains a **Right answer** column, and the top line says 16 of 17 test cases are right.
2. Press **Find the step that broke**. **Look up the transaction** reads **Broke here**: the explorer timed out and the agent took that for "not found". **Apply the rules** gave a wrong answer too, but only **Passed the mistake on**.
3. Under *Read an explorer timeout as "still pending"*, press **Run release check**. It reads **Blocked**: this fix breaks the case **Slow explorer, transfer never sent**. Press **Release** and it is refused.
4. Under *Ask the explorer up to three times, then hand over to a person*, press **Run release check**, then **Release**. Version 13 goes live and tells the user to wait.
5. Press **Roll back to version** 12. The wrong answer is back, and the test case still catches it.

## What it does

- **Test case** from a staff note, with the right answer for each step of the agent.
- **Step by step** view that separates the step that broke from the steps that were handed a mistake.
- **Release check** that compares the live version with the fix on the whole set of test cases.
- **Release log** with blocked, refused, released and rolled back versions.

## Why it is built this way

- **Each step is run again on its own with the right input.** A step that is still wrong is at fault. A step that comes right was handed a mistake. This needs the right answer per step, so it works only after the test case is written.
- **A model may write the test case, but code decides whether it counts.** The quote must be in the note. Network, runbook and transaction state must match the ticket and the explorer's record, and the action must follow the written rules. The runbook check uses keywords that fit these invented tickets, so real ones would need a better check.
- **A release needs a passing check that is still current.** If the live version or the set of test cases has changed since, the server asks for a new check. It does not ask who pressed the button, because the demo has no sign-in.
- **Open failures do not block a release.** Otherwise the first open mistake would stop the fix for the second. The limit: a case that was wrong before can stay wrong, and the check lists it as **Still wrong**.

![The first fix blocked because it breaks another case, the second free to release](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-mistake-release-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go server]
  S --> D[Draft: note to test case]
  D -->|optional| M[Model gateway]
  D --> C[Check against record and rules]
  C --> T[(Test cases in memory)]
  T --> F[Find the step that broke]
  T --> G[Release check: live version against fix]
  G --> R[Release or refuse, roll back]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | HTML, CSS and JavaScript, built into the binary |
| Model | If one is set, over an OpenAI-compatible chat address |
| Tests | Go tests, plus a run of the starting test cases |

## Run it

Needs Go 1.22 or newer, or Docker.

```bash
go test ./...
go run . eval   # runs the 16 starting test cases
go run .        # http://localhost:8080
```

```bash
docker build -t agent-mistake-release-gate .
docker run -p 8080:8080 agent-mistake-release-gate
```

## Technical details

- **Code:** `agent.go` is the four-step agent, `draft.go` writes and checks test cases, `diagnose.go` finds the faulty step, `gate.go` compares two versions, `desk.go` holds releases and rollback.
- **Model:** set `LLM_GATEWAY_URL` to use one. It writes the test case only. The request carries no key and no model name, so the gateway must choose the model. If the model is down, slow or its draft fails the check, plain keyword rules write the case. The page says which one did, and why a draft was dropped.
- **Tests cover:** the cause of each of the six failures, two faults in one run, both fixes for each failure after each combination of earlier fixes, refused model drafts, a model that is down or slow, checks that are out of date, and rollback.
- **Not included:** a real agent, explorer or ticket system. The agent's reading step is keyword code standing in for a model, so a check gives the same result twice. A real agent would need repeated runs per case. The two fixes for each failure are prepared in advance.
- **State:** in memory, shared by visitors, and reset on restart.
