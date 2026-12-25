# Rebuild small container images and release only what passes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://minimal-image-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that publishes small container images must react when a library gets a security fix. Which
published images still ship the old one, and is each rebuild safe to release? This app rebuilds
them, checks the result and offers for release only what passes.

**Live demo: [minimal-image-release-gate-demo.tanglement.dev](https://minimal-image-release-gate-demo.tanglement.dev)**

The images, packages and advisories are invented.

![The image portfolio with rebuild candidates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/minimal-image-release-gate/docs/main.webp)

## Try it

1. Press **Reset sample data**. Three images read "rebuild needed" and fluent-bit reads "blocked".
2. Press **Rebuild affected images**. The three now read "ready to promote", each with a candidate digest.
3. Press "Open nginx", read the stages and package changes, then press **Promote to stable**. Under **Superseded releases**, press **Retire**.
4. Press "Open fluent-bit". Four checks fail: it has a shell and setuid files, runs as root and is over its size budget. **Promote to stable** is disabled.
5. Under **Image definition**, delete `, bash, passwd`, add the line `run-user: _daemon_` above `platforms:`, and press **Build and test**. All gates pass and you can promote it.

## What it does

| Part | What it does |
|---|---|
| Image portfolio | Five images with state, fixable advisories, size, platforms and digests |
| Stages | Build, test, scan, sign and publish to a candidate |
| Checks | Seven checks by a Bash script, and a size budget |
| Findings and changes | Advisories found when the image was last built, and packages that differ from stable |
| Image definition | An editable YAML definition with **Build and test** |
| Documents | Links to an SBOM, the OCI index, and provenance with a signature |

## Why it is built this way

- **The shell, package manager and permission checks read the built image.** Each platform's layer is unpacked and searched. Limit: a shell or package manager is found by file name only.
- **Promotion does not rebuild.** The candidate that was tested becomes stable under the same digest. Limit: promotion is a step in this app's memory, with no registry behind it.
- **A vulnerability blocks only when it is critical or high and has a fix.** Others stay listed. Limit: the advisories are a short invented list, not a live feed.
- **The web app checks a signature before promotion.** It signs a passing build with Ed25519. Limit: the key is made at each start, so it proves nothing outside this process.

![A blocked image with its failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/minimal-image-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[YAML definition] --> B[Build OCI image per platform]
  C[Invented package archive] --> B
  B --> K[Bash checks and size budget]
  B --> S[Advisory scan]
  K --> P{All pass?}
  S --> P
  P -->|yes| G[Web app: SBOM, provenance, signature, candidate]
  G --> R[Promote to stable]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python, FastAPI, Uvicorn |
| Checks | A Bash script |
| Image | PyYAML definitions, OCI layout, amd64 and arm64 |
| Signing | Ed25519 through the cryptography library |
| Tests | pytest |

## Run it

Needs Python 3.11 or later with venv, and Bash.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn releasegate.app:app --port 8080
```

The same gates run from a pipeline with `python -m releasegate definition.yaml out/`. Give it a definition file, such as one copied from the app. It writes an OCI layout and SBOM, and exits 1 when blocked.

## Technical details

- **Definitions:** a rock-style YAML file names package slices. A name without a slice installs the whole package, extra files included.
- **Documents:** the SBOM is modelled on SPDX 2.3 and the provenance follows the SLSA statement shape.
- **State:** in memory, shared by all visitors and reset on restart. There is no sign-in, so any visitor can build, promote or reset.
- **Not included:** compiling software, a registry, a real vulnerability feed or a managed signing key. Sizes come from the invented package list.
