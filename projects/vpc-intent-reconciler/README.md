# Cloud network changes, checked before they are applied

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vpc-intent-reconciler.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A shared cloud network drifts from its plan: someone adds a rule by hand, and a route leaks
between customers. This app lists the differences, applies fixes and holds back actions that its checks flag.

**Live demo: [vpc-intent-reconciler.demo.tanglement.ai](https://vpc-intent-reconciler.demo.tanglement.ai)**

All networks and companies are invented. The network is simulated.

![The reconciliation plan with one blocked peering](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vpc-intent-reconciler/docs/main.webp)

## Try it

1. Press **1 · Plan reconciliation**. The sample shows seven actions, including a hand-added rule to delete and one blocked peering between two companies.
2. Press **2 · Apply unblocked actions**. Six are applied, the blocked one remains, and a table shows which networks can reach each other.
3. Press **Open SSH on the bastion to everyone**. The expected line is blocked as an admin port open to the internet.
4. Press **Expose http on the web group to the internet**. If approved, press **Accept into the intent**, then plan again to see the new rule.
5. Press **Peer our dev vpc with globex** or **Advertise 10.9.0.0/16 over the edge session** to see other refusals. Then press **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Plan and apply | Compares the intent with the simulated network and applies unblocked actions |
| Change request | Turns plain English into one change line and checks it |
| Intent and Fabric | The wanted and the current resources side by side |
| Eval | Scores the validator and the text parser on labelled cases |
| Explain | Asks a model to describe the plan, when a model is set up |

## How the AI is kept honest

- **The model writes one line.** A usable line is `ALLOW`, `REVOKE`, `PEER` or `ADVERTISE`, and points at groups, networks or sessions that exist.
- **Code gives the verdict.** New findings on the changed intent block it. A second fault of a kind the resource already has is missed.
- **A wrong verb is set aside.** Where the keyword parser can read the request, a model line with a different verb is dropped and the parser's line is used. A wrong target with the right verb gets through.
- **The explanation is narration.** The page labels it so. The plan table comes from code, and the model's text changes nothing.

![A change request blocked by the validator](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vpc-intent-reconciler/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page holds the state] --> A[Go JSON API]
  A --> D[Diff and apply]
  A --> C[Change request]
  C --> M[Model, or keyword parser]
  M --> V[Validator]
  V --> P
  D --> P
```

## Stack

| Layer | Choice |
|---|---|
| Service | Go 1.22, standard library only |
| Page | One HTML file embedded in the binary |
| Data | In memory in the browser, sent with plan, apply, change and explain calls |
| AI | A model endpoint set by `LLM_GATEWAY_URL`, with a keyword parser as fallback |
| Tests | Go tests for the diff, the checks and the API |

## Run it

Needs Go 1.22 or newer.

```bash
cd projects/vpc-intent-reconciler
go test ./...
go run ./cmd/vpcd eval   # score table
go run ./cmd/vpcd        # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to the base address of a chat completions server that needs no model name or key. Without it the parser translates and the explain button is hidden.

## Technical details

- **Deletes:** resources missing from the intent are removed, and the checks do not block a delete.
- **Model call:** a change request sends its text with the names of rule groups, networks and sessions, and the visitor's address as `x-visitor-id`.
- **Limits:** a request value over 128 KB, or with more than 200 resources in a list, is refused. There is no real data plane.
- **Eval:** hand-labelled change lines and phrases. The model's translation is not scored.
