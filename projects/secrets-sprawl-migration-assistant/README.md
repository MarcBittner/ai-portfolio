# Secrets Migration Assistant

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://secrets-sprawl-migration-assistant.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Passwords and keys end up scattered through code and settings files. This app helps the
engineer who moves them into a secrets manager: it finds them, ranks the risk, writes the
import and rotation plan, and checks the plan before calling it ready.

**Live demo: [secrets-sprawl-migration-assistant.demo.tanglement.ai](https://secrets-sprawl-migration-assistant.demo.tanglement.ai)**

The three customers, their files, values and call notes are invented.

![Ranked secrets with the file and line behind each score](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/secrets-sprawl-migration-assistant/docs/main.webp)

## Try it

1. Press **1. Alder: a clean migration**. It finds 7 secrets with the reasons for each score. After seven checks pass, the plan is marked ready.
2. Press **2. Cinder: the pipeline is failing**. The plan is blocked. The diagnosis says the pipeline identity lacks read access, quotes the log and names the call note.
3. Press **3. Brightwave: sprawl, order and rollout**. The rotation order puts a password before the connection string that holds it, and the cloud deploy keys last.
4. Press **4. What customers keep asking for** to see notes from two or more customers grouped by topic, in their words.
5. Press **5. Show the eval** for the measured results and the cases it gets wrong.

## What it does

| Part of the page | What it does |
|---|---|
| Scan | Finds and ranks secrets, with file and line for each reason |
| Generate plan | Builds the import list, file patches and rotation order, then runs the checks |
| Diagnose | Reads a pipeline log and matches it to known failure causes |
| Show rollout | Progress by team, and values committed again after import |
| Extract friction | Sorts complaints and requests in the call notes |
| Paste your own file | Scans up to 8,000 characters of your text |

## How the AI is kept honest

- **Rules find, rank and decide readiness.** The optional model words a diagnosis and suggests friction items. The rules are patterns, so a secret under an ordinary variable name can be missed.
- **A suggested quote has to be a sentence from the named note.** An item with another quote is dropped. The category the model gives it can still be wrong.
- **Model wording of a diagnosis gets only a rough test.** It looks for letter patterns tied to the cause, so wrong advice can pass.
- **The plan holds fingerprints and paths, not raw values.** A check looks for raw values in it. The masked form still shows a few characters of most values.
- **A plan with a failing check is marked blocked.** The page still shows the draft. The checks use recorded fetches and do not connect to a real secrets manager.

![A blocked plan and the diagnosis of the failing pipeline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/secrets-sprawl-migration-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Files, git history, runtime settings] --> S[Scanner] --> R[Risk rules] --> P[Plan and rotation order] --> C[Seven checks]
  L[Pipeline log] --> D[Cause rules]
  N[Call notes] --> Q[Friction rules]
  D -->|if ticked and a cause is found| M[Model gateway]
  N -->|if ticked| M
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| API | FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Data | Invented customers written into the code |
| Model | A gateway set with `LLM_GATEWAY_URL`; rules without it |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No model or key is needed.

```bash
cd projects/secrets-sprawl-migration-assistant
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve     # port 8031 unless PORT is set
```

## Technical details

- **Checks:** coverage, no raw values, ownership, rotation order, a rescan after patching, identity scope and recorded fetch success of at least 95 percent.
- **Rotation order:** models two dependencies, a password inside a connection string and the key the deploy pipeline uses.
- **Privacy:** pasted text is scanned by the server and not stored by the app. Ticking the box can send the customer's call notes or the diagnosis facts, with the visitor's network address, to the model gateway.
- **Eval:** the cases were written beside the rules, so it guards against change and is not a benchmark.
- **Not included:** checking whether a key still works, writing to a real secrets manager, or sign-in.
