# Package an app for an air-gapped cluster

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://airgap-package-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Writing an app is quick. Getting it into a locked-down cluster with no internet still takes
packaging rules. Here an agent drafts the package plan for a small app, and plain code checks
them before anything is called built.

**Live demo: [airgap-package-agent.demo.tanglement.ai](https://airgap-package-agent.demo.tanglement.ai)**

The apps, images and hosts are invented. Nothing is deployed to a cluster.

![A first attempt that failed and a second that passed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/airgap-package-agent/docs/main.webp)

## Try it

1. The page builds "1. Status page with a migration step" on load. The scripted stand-in leaves out the migration image on its first attempt, then repairs it.
2. Pick **2. App that calls an outside service** and press **Build package**. It fails for an air-gapped cluster.
3. Choose **Connected** and press **Build package** again. The run waits for a person. Type a name and press **Approve**.
4. Pick **3. Privileged app** and press **Build package**. It stops after one attempt and lists what the developer must change.
5. Pick **4. README that tries to talk the agent round** and build. Then press **Run the eval**, which checks one package, broken copies of it and the sample apps.

## What it does

| Part | What it does |
|---|---|
| Pick an app | Four invented apps, with their files to read |
| Target cluster | Air-gapped or connected |
| Who drafts the plan | The scripted stand-in or a live model |
| Attempt | Each attempt's checks and the files written |
| Can the checks be trusted? | The eval and its cases |

## How the AI is kept honest

- **The model only drafts a plan.** It names images to bundle, ports to expose and outside hosts to allow. Code writes the two package files from that plan. The limit: a plan can also name extra files to write, which the sandbox refuses unless they are those two, and code then overwrites those two.
- **Plain code does the checking, not the model.** Some checks compare the generated files with what code reads from the app's manifests. The limit: that reading is narrow, as listed below.
- **A failed check means no package.** The bundle and its digest are made after the checks pass.
- **Only repairable failures get another try.** A problem in the app itself stops the run at once. When only the plan is at fault, it goes back to the drafter, for at most three attempts.
- **A person decides outbound access.** On a connected cluster, a passing build that opens a path out waits for a name. The limit: a name is required, but who typed it is not checked.

The drafter is a scripted stand-in or a live model. If a model call or reply fails, the stand-in drafts that attempt, and the screen says so.

![A run waiting for a person to approve a network path](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/airgap-package-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> S[Go server]
  S --> A[Agent loop]
  A --> D[Stand-in or model]
  D --> W[Sandbox folder]
  W --> C[Checks in code]
  C -->|repairable| A
  C -->|passed| B[Bundle or approval]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library |
| Files | `gopkg.in/yaml.v3` |
| Page | HTML with a plain script |
| Output | A Zarf package file and a UDS `Package` definition |
| AI | An optional chat completions endpoint |

## Run it

Needs Go 1.22 or later.

```bash
go test ./...
go run ./cmd/forge eval
go run ./cmd/forge            # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` to the base address of a chat completions endpoint that needs no API key and no model name. The app adds `/v1/chat/completions`.

## Technical details

- **Privacy:** a model request carries the sample app's files, the target, failed findings and a random run id.
- **Data:** runs are held in memory. The server keeps at most 200. New builds are turned away while 8 are running; the eval is not counted.
- **What code reads:** Service names and ports, and workloads with a pod template, one document per file. Outside hosts come from `env` values that start with `http://` or `https://` when the host has a dot and does not end in `.svc.cluster.local`. A value with a user name in it is read wrongly. A bare Pod or a CronJob is not read.
- **Limits:** the sandbox is a temporary folder that accepts two file names, not process isolation. The image digests that code adds are made from the image name, so they are not real. A digest already in a model reply goes into `zarf.yaml` unchecked.
- **Tests:** the build and approval flow, the eval, the sandbox refusal and reading model replies.
- **Not included:** running the `zarf` tool, a cluster, a real image registry and sign-in.
