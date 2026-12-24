# Share move access check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://share-move-access-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A company moves a Windows file server to SharePoint. The old permissions use things SharePoint
does not have, so a plain copy opens files to the wrong people, and Copilot can then quote them.
This app shows who would gain or lose access, plans the groups that prevent it, and writes the script.

**Live demo: [share-move-access-check-demo.tanglement.dev](https://share-move-access-check-demo.tanglement.dev)**

The office, its people and its files are invented.

![Folders against people, with red cells for everybody who would get more access than today](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/share-move-access-check/docs/screenshot.png)

## Try it

1. Open the page. It says **Hold this wave.** If the permissions are copied, 15 of 20 people could open files that are closed to them today, and 2 people would lose access they have today.
2. Under **What stops it**, press **See one person** for Survey Team Closure. A deny entry keeps Dale Mercer out today, and it would be gone.
3. Press **Ask** with Dale's question already filled in. After the move the imitated assistant tells Dale that the survey team closes.
4. Press **Plan the groups**. Nobody on the people list gains or loses access by accident any more, and the answer to Dale is the same as today. One question is left for the owner of the staff reviews: they are open to everybody. Press **Only people who can change it**.
5. The page says **This wave can move.** Press **Download the script** for the PowerShell that sets the permissions.

## Screens

| Screen | What it does |
|---|---|
| Access check | Who can open what, why, test questions, and the planned groups |
| Your own share | Takes the output of `icacls`, the groups, the people, the share permissions and a list of files |

## How the AI is kept honest

- **Access is worked out by code, not by a model.** `engine.py` reads the entries in the order Windows does: for each right, the first entry that names it decides. `test_rules.py` compares it with cases worked out by hand.
- **The model gets only files the person can open.** The list is cut before the question is sent.
- **An answer is checked before it is shown.** Each sentence must name its file. Each number, and each full name from the people list, must be in that file. If not, fixed rules answer instead. A sentence that twists the meaning with the right numbers still passes.
- **It works without a model.** The answer is then quoted, not written: fixed rules pick the sentences that share the most words with the question. The page says which wrote it.

![The reason Dale Mercer gets access, and the answer an assistant would give before and after](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/share-move-access-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> P[icacls reader, acl.py]
  A --> D[People and nested groups, people.py]
  P --> E[Access today, after a copy, after the plan, engine.py]
  D --> E
  E --> S[PowerShell script, script.py]
  E -->|files the person can open| Q[Language model, or fixed rules]
  Q --> C[Check against the named files, answer.py]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI |
| Page | TypeScript, React 19, Vite 7 |
| Script | PowerShell with the PnP.PowerShell module |
| Model | An OpenAI-compatible address, optional, called with httpx |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/share-move-access-check/web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=https://your-model-address   # optional
uvicorn accesscheck.main:app --port 8080
```

## Technical details

- **What a copy means here:** each allow entry becomes Read, Contribute or Full Control. Deny entries, the limit on the share and "folder only" are dropped. Groups that exist only on the file server are lost. Your migration tool may differ.
- **The plan** uses domain groups whose listed members all may have the access. A group with a member who is not on the people list is left out. People left over get one new group. It gives rights to groups, not to single people, and it compares its own result with today's access.
- **The script** sets permissions on empty folders before files are moved. It stops before it changes a permission if a group is missing, or if a new group is already there with other members. It ran in PowerShell against stand-in commands for the sample and for a new group of 45, not against a real Microsoft 365 tenant.
- **What stops a wave besides access:** an account that is in no list, a group member who is not on the people list, a file with permissions of its own, and a confidential file that nine of ten people or more can open.
- **Privacy:** what you paste is not stored on the server. It stays in your browser until you reset. With a model set up, a question sends the text of up to three files to it. At most 60 model calls an hour.
- **Limits:** 3,000 people and 600 folders with permissions of their own. The `icacls` output must come from a Windows set to English.
- **Not included:** sign-in, a tenant connection, moving files, external sharing, and CREATOR OWNER rights.
