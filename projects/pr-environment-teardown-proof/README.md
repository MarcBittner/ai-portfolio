# Client environments by pull request, with proof of teardown

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pr-environment-teardown-proof.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Teams that run separate environments for many clients need each one built the same way and
fully removed at the end. This demo checks a proposed environment, builds it in a simulated
cloud account, deletes it and then looks for what was left behind.

**Live demo: [pr-environment-teardown-proof.demo.tanglement.ai](https://pr-environment-teardown-proof.demo.tanglement.ai)**

All clients are invented and no cloud account is touched.

![A pull request with its ten gates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pr-environment-teardown-proof/docs/main.webp)

## Try it

1. The page opens on a new client environment that passes ten gates. Press **Merge: create the environment**.
2. Read the simulated isolation tests, the resources created and the monthly cost estimate. Press **Delete the environment file**, leaving the box ticked.
3. The destroy reports success, but the proof fails: a volume, a snapshot and a log group remain. Press **Remove them and prove it again** to get a receipt.
4. Press **Pull request from a coding agent**. Five gates fail. Press **Apply the fixes**.
5. Type a request in plain words in the box and press **Draft the environment file**.

## What it does

| Part | What it does |
|---|---|
| Open a pull request | Loads one of three sample requests and runs the gates |
| Draft the environment file | Turns a plain request into an environment file |
| Apply the fixes | Changes settings so that each of the three samples passes |
| Write review comment with model | Writes a short comment on the gate results |
| Environments in this account | Lists your environments beside two other clients |
| Audit trail | Lists the newest entries, such as merges and teardowns; each entry hashes the one before |

## How the AI is kept honest

A model can do two jobs: find the client name in a request, and word the review comment. With no gateway set, built-in rules do both and the page says so.

- **A failing gate stops the merge.** The server runs the gates again when you merge. The limit: the gates believe the file, so a file that says its image is signed passes.
- **The account is scanned after a destroy.** The check looks for tags and names, not at what the destroy reported. The limit: the account is simulated, and the three leftovers are planted by the code.
- **The model does not pick the region.** Residency comes from a word pattern over your text. The limit: the pattern is crude, and "give us admin" reads as United States residency.
- **Some model comments are thrown away.** A comment is dropped if it is over 700 characters, has digits that the gate findings lack, or uses a listed approval phrase while a gate fails. The limit: other wordings of approval pass.

![A failed teardown proof listing what was left behind](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pr-environment-teardown-proof/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> S[Environment file] --> G[Gates]
  G --> C[Simulated cloud account]
  C --> P[Teardown proof]
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional gateway with a chat completions route, set by `LLM_GATEWAY_URL` |
| Storage | No database; state is kept in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/pr-environment-teardown-proof
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn prenv.api:app --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Gates:** each is a small function that returns a reason and a fix when it fails. They cover identity, admin access, outbound traffic, the public edge, signing, the bill of materials, agent credentials, model spend, residency and budget.
- **Isolation tests:** they are worked out from which kinds of resource exist. No network call is made.
- **Name matching:** for an environment named `north` or `default`, the scan also lists resources of other clients, and the cleanup button then removes them. Do not treat the cleanup as safe.
- **After cleanup:** the second proof does not compare the other clients with an earlier state.
- **Limits:** an account holds at most eight environments, two of them the other clients.
- **Privacy:** there is no database. When a gateway is set, it receives your request text or the gate findings, plus your network address.
- **Data:** the sample requests, module versions and costs are invented. Costs are an illustration.
- **Tests:** pytest covers the sample gate results, the fixes, a blocked merge, the teardown proof, the refusal to delete the other clients by name and a rejected approval comment.
- **Not included:** real Terraform, real provider scans and real admission control.
