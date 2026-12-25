# GPU Deploy Admission

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-deploy-admission-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

Several teams share one cluster of graphics processors, and one careless deploy can reach another
team's cards or files. This app checks a deploy before it would run, refuses a set of risky
settings with advice on each, and can apply some safe settings for the team.

**Live demo: [gpu-deploy-admission-demo.tanglement.dev](https://gpu-deploy-admission-demo.tanglement.dev)**

All teams, images, signatures and deploys are invented.

![A rejected notebook deploy with each problem and its fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-deploy-admission/docs/main.webp)

## Try it

1. With **Vision team: GPU notebook built on a laptop** selected, press **Check deploy**. It is rejected with 7 things to fix.
2. Press **Use the fixed manifest**. Two things remain, both about the image.
3. In the text box, change the image name from vision/notebook:latest to vision/trainer:2.4. Press **Check deploy**, then **Use the fixed manifest**. The verdict turns to admitted.
4. Under **Fix the road, not the teams**, 2 of 24 deploys pass. Tick **Platform does this** for `pinned-digest`, `hardened` and `no-token`. The count rises to 22 of 24.
5. Press **Run the attacks**: 0 of 15 get through. Then choose `gpu-scheduler` under **Remove one rule**: 2 of 15 get through.

## What it does

| Part | What it does |
|---|---|
| Check a deploy | Judges a pasted manifest against eight rules and offers a fixed copy |
| Fix the road, not the teams | Counts how many of 24 sample deploys miss each rule, and lets the platform apply three settings |
| Attack the design | Tries 15 tricks against the compliant sample, with a rule removed if you choose |

## Why it is built this way

- **Platform settings are applied to a copy, then the rule is checked again.** A problem that the change did not remove is still refused. There are three such settings: pinned image, hardened container and no API token.
- **An image in a container list needs a signature that matches its repository and digest.** A signed digest from one repository is refused under another. Image volumes are not checked. The signer and the registry are a fixed list built into the program.
- **The policy refuses a container marked `privileged: true` rather than editing it.** It checks the init, debug and ordinary container lists. The page reads "yes" or "on" as text, so those pass. The fixed copy offered on the page removes the flag, for you to review.
- **The team label is trusted.** A deploy must sit in the namespace named after its label, so one labelled speech in `tenant-speech` passes whoever sends it. Node selectors are not checked either.

![The attack table with one rule removed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-deploy-admission/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|manifest and ticked settings| A[Go HTTP server]
  K[AdmissionReview request] --> A
  A --> P[Policy: rule by rule, set and check]
  P --> R[Built-in signed image list]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22 |
| Manifests | `gopkg.in/yaml.v3` |
| Signatures | ed25519, from the standard library |
| Page | HTML with a small script |
| Container | Docker, on a distroless base image |

## Run it

Needs Go 1.22 or later. No database is required.

```bash
go test ./...
go run .
```

Then open http://localhost:8080, or the port you set in `PORT`.

## Technical details

- **Webhook:** `POST /admit` takes an AdmissionReview. It applies the three platform settings whatever is ticked on the page. When it returns a patch, the patch replaces the object's whole spec.
- **Kinds:** Pod, Deployment, Job, StatefulSet and DaemonSet are read. Other kinds are refused.
- **GPU variables:** in a list of variables, names starting with `NVIDIA_` are refused, as is a non-empty `envFrom` list. Other variable names are not examined.
- **Limits:** a JSON value over 64 KiB is refused.
- **Privacy:** there is no sign-in, and the server does not store what you paste.
- **Tests:** the compliant sample, the notebook and service samples, the attacks with the platform settings on and off, the two that open when the GPU rule is removed, that the platform settings raise the admitted count, an unknown kind and one AdmissionReview.
- **Not included:** a cluster install (TLS, webhook registration), a real registry or signing service, network policy, and the runtime settings that also decide GPU isolation.
