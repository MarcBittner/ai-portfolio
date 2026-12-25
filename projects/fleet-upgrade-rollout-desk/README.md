# Fleet Upgrade Rollout Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fleet-upgrade-rollout-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

A platform team has to move many services to a new version of a shared library. By hand it
takes months, and letting software push straight to production is not safe. This app writes each
change, checks it, asks the owning team, and releases it to a little traffic first.

**Live demo: [fleet-upgrade-rollout-desk-demo.tanglement.dev](https://fleet-upgrade-rollout-desk-demo.tanglement.dev)**

The 214 services, teams, code and traffic are invented.

![The fleet after the first rollout, with rolled back services listed first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fleet-upgrade-rollout-desk/docs/main.webp)

## Try it

1. Press **Reset fleet**, then **Run agents**. The tiles show 202 waiting for an owner and 7 needing a person.
2. With the team list on "every team", press **Approve**, then **Roll out approved**. 190 go live and 12 roll back.
3. Press the top row, a rolled back service. Its new default timeout is too short for a slow dependency. Press **Let the agent repair it**, **Approve this change**, then **Roll out approved**. It goes live.
4. Set the list beside **Services** to **needs a person**, press a row, then **Ask a model for a fix**. With a model, its code is checked. Without one, the page says no model is configured.
5. Under **Try to misuse the agent's token**, press the buttons. Each attempt is refused and logged.

## What it does

| Part | What it does |
|---|---|
| Run agents | Rewrites services that are "not started" and still on version 2, and checks them |
| Services | The list with status and reason, and a filter by status |
| Change | Diff, checks, rollout result and token for one service |
| Try to misuse the agent's token | Five attempts to step outside the token |
| Activity log | The latest 15 events |

## How the AI is kept honest

- **A change reaches an owner after it type-checks against version 3.** The check uses Go's type checker on a short stand-in for the library, written into the code. The context check is weaker: it searches the file for the text "client.Get(ctx", so a comment can satisfy it.
- **A change that compiles is still rolled out in stages.** It gets 5, 25 and 100 percent of traffic and rolls back when errors pass 0.5 percent. The rollout reads a timeout written as `httpkit.Timeout(httpkit.Seconds(30))`. The traffic is simulated from a latency figure given to each service.
- **A model's answer goes through the same checks and waits for the same approval.** The checks do not compare behaviour, so an answer that changes the upstream address still reaches the owner.
- **The agent's token cannot approve a change.** It is signed, names one repository and lasts five minutes. The limit: the approve route asks for no token and there is no sign-in, so whoever can reach the server can approve.

![One repaired service with its diff, checks and rollout stages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fleet-upgrade-rollout-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Go server, state in memory]
  S --> R[Rewrite rule] --> C[Type check]
  S -->|button press| M[Model gateway] --> C
  C --> O[Owner approval] --> G[Simulated staged rollout]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library `net/http` |
| Rewrite and checks | `go/parser`, `go/format` and `go/types` |
| Tokens | HMAC signature with `sha256`; claims name who the work is for and who does it |
| Model | A chat completions gateway at `LLM_GATEWAY_URL`, not required |
| Page | One embedded HTML file with inline script |
| Container | Docker, on a distroless base image |

## Run it

Needs Go 1.22 or later. No database is required.

```bash
go test ./...
go run .
```

Then open http://localhost:8080, or the port you set in `PORT`.

## Technical details

- **Data:** the fleet is built from fixed rules, and the simulated traffic is seeded by service name, so a first run gives the same counts each time.
- **Model:** asked when someone presses the button, for a service marked "needs a person". The service's source file is sent. The request names no model.
- **Privacy:** state is in memory and shared by visitors. **Reset fleet** or a restart clears it.
- **Tests:** the whole campaign, context threading, rejected bad fixes, token refusals and some HTTP routes.
- **Not included:** real repositories or pull requests, real traffic, sign-in and storage.
