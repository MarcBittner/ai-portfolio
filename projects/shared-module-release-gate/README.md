# Shared Module Release Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-module-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A platform team publishes a Terraform module that many other teams use to run their databases. One rename
in it can delete a database in another team's workspace. This app works out, before publishing, what the new version does to every workspace, and which version number is safe to give it.

**Live demo: [shared-module-release-gate-demo.tanglement.dev](https://shared-module-release-gate-demo.tanglement.dev)**

The module, teams, workspaces and state files are invented.

![Eight workspaces and the verdict on version 3.3.0](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-module-release-gate/docs/screenshot.png)

## Try it

1. The page opens on **Do not publish 3.3.0**. Six of eight workspaces would take it on their next run, and each of the six would lose data or stop half way.
2. Press **Add 2 moved blocks to the module**, then **Add 3 moved blocks to 2 workspaces**. The **Destroys** column falls to 0 except for ledger-prod.
3. Open **ledger-prod**. Its database is not encrypted, the new version insists on it, and a moved block does not help.
4. Press **4.0.0**. The answer becomes **Publish, with a hold: 4.0.0**: its version rule keeps ledger-prod away from that number. Read **The way back**: pinning 3.2.0 again would destroy 24 objects.
5. Under **Files**, change the `description` of the security group in the candidate `main.tf`. AWS cannot change it in place, so the answer turns back to **Do not publish 4.0.0**.

## What it does

| Part | What it does |
|---|---|
| Verdict | Compares the next patch, minor and major number, and offers the missing `moved` blocks |
| Workspaces | Who takes the version on the next run, what is destroyed, and the result |
| Plan | Each object, the attribute that forces a replacement and what happens to the data |
| The way back | What pinning the old version again would destroy, and the reversed blocks that prevent it |
| Files | Edit the candidate, the published version, a workspace file or its state, or bring your own |
| Release note | What each team has to do, ready to copy |

## Why it is built this way

- **Checked against the real tools.** Terraform 1.17.3 planned 67 small cases, and with AWS provider 6.75.0 the eight workspaces in eight situations. The plans are in `tests/golden`, and the engine must give the same ones. Outside those cases it can be wrong, so run the real plan too.
- **The version number is part of the risk.** Terraform's lock file does not lock modules. A rule such as `~> 3.2` takes 3.3.0 on the next fresh `terraform init`, so the same change can be safe as 4.0.0. A workspace with an open rule such as `>= 3.0` takes that too.
- **Some fixes belong to the caller.** When copies are keyed by a caller's own input, a shared block cannot name them. Those blocks go in the workspace, in the change that raises the version, and only that team can land them.
- **A proposal is planned before it is offered.** The drop in destroyed objects on the screen comes from planning again with the new blocks. Blocks are proposed only for a clear match of name or settings. Doubtful pairs are listed to check by hand.
- **What it does not understand counts as unsafe.** An unknown function, a changed provider or a condition known only after the apply gives **Not judged**. An output that still uses an old name gives **Plan fails**. New resources are not checked against the provider's schema.

![A forced replacement, with the reason and the advice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-module-release-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: holds the whole draft] -->|POST /api/check| A[FastAPI]
  C[Command line] --> R
  A --> R[Release rules]
  R --> P[Plan engine: inputs, moves, differences]
  P --> H[Terraform language parser and evaluator]
  P --> K[(catalogue.json, recorded from the AWS provider)]
```

## Stack

| Layer | Choice |
|---|---|
| Engine and API | Python 3.11, FastAPI, Pydantic |
| Screen | TypeScript, React 18, Vite |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd web
npm ci
npm run build
npm test
cd ..
pip install -e ".[dev]"
pytest -q
python -m uvicorn modulegate.main:app --port 8080
```

The same check for a pipeline. It exits with 1 when the release must not go out:

```bash
cd src/modulegate/sample
python -m modulegate --current current --candidate candidate --from 3.2.0 --to 3.3.0 --workspaces workspaces
```

## Technical details

- **Privacy:** the server stores nothing and logs no input. A refused request does not repeat what was sent, and values marked sensitive are masked. For real state files, use the command line.
- **Visitors:** the draft lives in the browser tab. Visitors do not see each other, a server restart keeps the draft, and a reload starts from the sample.
- **Limits per check:** 25 workspaces, 3 MB, 300 instances per module, and a time budget for expressions.
- **What it knows:** 16 AWS resource types and their common attributes, recorded by `tools/record_catalogue.py`.
- **Tests:** version rules, data loss, moves, forgotten references, broken state files and hostile code, and the recorded plans. `tools/fuzz_moves.py` compares random modules with real Terraform, by hand, not in CI.
- **Not included:** modules inside modules, `count` on the module block, data sources, `dynamic` blocks, private registries, and changes made outside Terraform.
