# Release chain evidence board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-chain-evidence-board-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a release goes out, a team needs to show what is inside it and where it was built. This
board checks each service's parts list, signatures and settings and says whether it may ship.

**Live demo: [release-chain-evidence-board-demo.tanglement.dev](https://release-chain-evidence-board-demo.tanglement.dev)**

All services, packages and advisories are invented.

![The board of services with one blocked release opened](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-chain-evidence-board/docs/main.webp)

## Try it

1. Open the page. The counters show 3 that ship and 5 blocked.
2. Press **restore-orchestrator**. Four checks read Fail, each with what was found.
3. Press **Apply all fixes**. The heading changes to Ships and the row shows SLSA build level 2.
4. Under **Simulate an attack**, pick **Image replaced in the registry after signing**. The parts list, signature and provenance checks fail and show both image digests.
5. Set **Policy mode** to **Audit**. The blocked count drops to zero and failing releases read "Ships with findings".

## What it does

| Part | What it does |
|---|---|
| Repository | Lists each service with its verdict, failed checks and build level |
| Advisories | Shows high and critical advisories, with a risk exception button |
| Simulate an attack | Tries an image swap, a laptop signing key or a parts list edit |
| Download evidence pack | Saves the checks, the public key and what the release attached, as JSON |
| Files to commit | Shows a Kyverno policy and a sample pipeline |

## Why it is built this way

- **Signatures are checked for real.** Signed statements use ECDSA P-256 and name the image digest, so they stop matching a swapped image. The limit: a release with nothing signed has no statement to fail.
- **Audit and Enforce run the same checks.** The limit: nothing outside this page is blocked.
- **A risk exception has a number of days.** It covers an advisory while that number is above zero. The limit: nothing counts the days down.
- **Each check names a NIST secure development practice.** The limit: the mapping is written by hand in the code.

![A release blocked after its image was replaced](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-chain-evidence-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|visitor changes| A[FastAPI app]
  A --> R[Build sample release]
  R --> S[Sign statements]
  A --> V[Verify checks]
  S --> V
  A --> F[Policy and pipeline files]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Signing | The `cryptography` library |
| Page | One HTML file with its own script |
| Data | Sample services in the code, no database |
| AI | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/release-chain-evidence-board
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn chainboard.api:app --port 8041   # open http://127.0.0.1:8041
```

## Technical details

- **Checks:** protected release branch, signed commits, short-lived build credentials, parts list matches the image, no open high or critical advisory, image signature, provenance from the trusted builder, and a hardened workload.
- **Sample settings:** the branch, commit, credential and workload checks read flags in the sample data, not a real repository.
- **State:** the server does not store your changes. The interactive API pages are at `/docs`.
- **Files to commit:** they are samples to read and are not run here. The GitLab file has no provenance step.
- **Not included:** calls to GitHub, GitLab, a registry or a cluster, and a public signing log.
