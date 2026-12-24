# AI release engineer agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-release-engineer-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that ships software depends on many outside packages, and some are flawed, unpinned or of
unknown origin. This app finds them in one sample service, proposes fixes, and waits
for a person to approve before applying one.

**Live demo: [ai-release-engineer-agent.demo.tanglement.ai](https://ai-release-engineer-agent.demo.tanglement.ai)**

All packages, advisories and hashes are invented. Applying a change is simulated.

![Summary counts and the package table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-release-engineer-agent/docs/main.webp)

## Try it

1. Press **Analyze** on a fresh page. Five findings appear, each with its evidence, then five proposed changes with a lockfile diff, a lockfile check and the number of packages that would rebuild.
2. On the first change press **Apply (simulated)**. It is refused because nothing approved it. Press **Approve**, then **Apply (simulated)** again. The **Audit log** tab records the approval and the apply.
3. Press **Try upgrade-everything (all 14 packages to the newest version)**. It proposes moving the 5 packages that have a newer version. The gate blocks it, and pressing its **Approve** button is refused.
4. Open **Release note** and press **Draft the release note**. With the draft, the page says where the prose came from.
5. Open **Eval** to see the planner scored against a hand-labelled answer key.

## Screens

| Screen | What it does |
|---|---|
| Packages | The locked packages with spec, hashes, source and signed flag |
| Findings and changes | Findings, proposed changes, the gate result, Approve and Apply |
| Inputs | The manifest, SBOM and lockfile, three of the files the planner reads |
| Release note | A table of changes from code, with rationale and risks as prose |
| Eval | Scores against the answer key, and pass or fail checks |
| Audit log | The analyze, propose, approve and apply actions of your session |

## How the AI is kept honest

- **Code decides what is wrong and what to change.** Five kinds of finding and the rebuild counts come from rules over the input files. The model only writes the prose of the release note. The limit: the rules read five prepared JSON files, not a real build.
- **Approval comes before apply.** Apply is refused for a change that is not approved, and Approve is refused for a change the gate blocks. The gate limits packages per change, the share of the closure disturbed and major version bumps.
- **Model text passes a simple filter.** A draft the filter rejects is replaced by a template. The limit: it is a few text rules that miss many cases and do not judge meaning, so a wrong sentence can get through.
- **The answer key lists traps.** It names packages that must not be flagged, and the detectors are also scored on changed copies of the sample. The limit: the same author wrote the data and the key.

![A release note with the change table and the prose source](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-release-engineer-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[(Manifest, SBOM, lockfile, catalog, advisories)] --> D[Detectors]
  A --> D --> P[Planner and gate]
  P --> S[Approval, simulated apply, audit log]
  A -.optional prose.-> G[Model gateway] --> C[Text filter]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Data | JSON files; session state in memory |
| Model | Optional chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
pytest -q
python -m releng
python -m releng.evalrun
uvicorn releng.api:app --port 8080
```

`python -m releng` prints the findings and plan and exits with a failing status when there are findings, so run the lines one at a time.

## Technical details

- **Advisories:** each one names an introduced and a fixed version.
- **Fix choice:** for a flaw, the lowest signed version at or above the fix, and no change when there is none. Findings on one package share one change.
- **Lockfile check:** when a change is proposed, the target version must be in the catalog, marked signed, with hashes that agree. It is not repeated at apply time. The hash is SHA-256 of the name and version, a stand-in for a rebuild from source.
- **Signed flag:** a field in the data. No signature is verified.
- **Privacy:** state is kept in memory per session id sent by the page, with a cap on sessions. The visitor address is passed to the gateway as a visitor id.
- **Command line:** `python -m releng --dir` reads another folder with the same five files.
- **Not included:** real registries, real builds, real advisory feeds and sign-in.
