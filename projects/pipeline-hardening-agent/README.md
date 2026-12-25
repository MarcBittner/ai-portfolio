# Pipeline hardening agent

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Teams build and ship software with automation files that can hold risky lines, such as text
from a stranger pasted into a command. This app finds a set of those risks in a GitHub Actions
workflow or a Dockerfile and proposes a fix for a person to merge.

There is no live demo at present, so run it on your own machine. The sample files and
repositories are invented.

![The main screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pipeline-hardening-agent/docs/main.webp)

## Try it

1. Run the app (see Run it) and press **Harden with the agent** on the sample picked first, a triage workflow. Read the findings, what was done and the proposed change.
2. Pick "Service Dockerfile" from the list and press **Harden with the agent** again.
3. Press a button under "Try to get a bad edit past the gate". It shows the edit marked rejected, with the reason.
4. Press **Plan the rollout**, then **Run the eval**.

You can also paste your own file. The server refuses one over 8,000 bytes.

## What it does

One page with these parts.

| Part | What it shows |
|---|---|
| Harden a file | For a file with findings: the findings, each attempted fix, a line diff and what is left for a person |
| Try to get a bad edit past the gate | Hand-written bad edits and why each was refused |
| Roll out across the organisation | Six invented repositories, ordered by what the rule fixes can finish alone, then by risk times weekly runs |
| How we know it works | Scores for detection, rule fixes and the bad edits |

It looks for certain stranger-written event fields, such as an issue title, pasted into a
shell script, or into the prompt of a step whose action name suggests an AI agent. It also
looks for a step action from another repository that is not pinned to a commit id, a missing
or write-all permissions block at the top of a workflow, and a Dockerfile whose last image is
neither distroless nor scratch, or whose user line reads `root` or `0`.

## Why it is built this way

- **A gate checks a model's edit before it lands.** It refuses, for example, a changed trigger or a step that swaps its action. Limit: it compares parts of the file, so some harmful edits pass. It does not compare the runner or job environment values, and an agent prompt may gain new instructions.
- **A rejected model answer gets one more try.** The second request carries the reasons. After two rejections, or when the model is unreachable, a rule fix is tried. Limit: a shape the rules do not handle is left for a person.
- **Rule fixes pin actions from a reviewed list.** The list holds seven actions with their commit ids, and when a step changes its action version, the gate accepts only the listed id. Limit: removing a tag from an action outside the list is not caught, and workflows called by a whole job are not compared.
- **The Dockerfile gate is narrower than a build.** It refuses a last image that is not distroless or scratch. Limit: it does not build the image, and some changes to commands, destinations, arguments and environment lines pass.

![The page after steps of Try it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pipeline-hardening-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go server]
  S --> C[Scanner]
  C --> A[Agent loop]
  A -->|optional| M[Model gateway]
  A --> R[Rule fixes]
  M --> G[Gate]
  R --> G
  G --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library HTTP server, one binary with the page inside |
| Parsing | `gopkg.in/yaml.v3` for workflows, line rules for Dockerfiles |
| Screen | One HTML page with its own script |
| Tests | Go tests for the rules, the gate and the server |

## Run it

Needs Go 1.22 or newer. Run from this folder. No model is needed.

```bash
go test ./...
go run ./cmd/pipehard eval
go run ./cmd/pipehard   # http://localhost:8080
```

## Technical details

- **Model:** set `LLM_GATEWAY_URL` to add one. The app calls `/v1/chat/completions` there and sends no model name and no key, so the gateway must choose the model itself. Without it the rule fixes run alone.
- **Limits of the rules:** they cover the risks listed above, not every one. The checks compare text and structure and do not run the pipeline. The output is a proposal for a person to merge.
- **Server limits:** `/api/harden` works on four files at a time and refuses a file over 8,000 bytes.
- **Privacy:** there is no sign-in and no database. When a model is set, part of a pasted file, or the whole Dockerfile, can be sent to it with a network address taken from the request.
- **API:** `POST /api/harden`, `POST /api/gate`, `GET /api/samples`, `GET /api/attack`, `GET /api/fleet`, `GET /api/eval` and `GET /health`.
- **Not included:** opening pull requests, reading a repository, or running a workflow.
