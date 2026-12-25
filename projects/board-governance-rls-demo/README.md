# Board meeting minutes, with each organisation's records kept apart

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://board-governance-rls-demo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A nonprofit board keeps confidential notes, and a funder should get only the board meetings the chair shares. This app
signs people in with a password and a one-time code, turns a transcript into action items that
point at their line, and records changes in a hashed log.

**Live demo: [board-governance-rls-demo.demo.tanglement.ai](https://board-governance-rls-demo.demo.tanglement.ai)**

The organisations, people and meetings are invented.

![A meeting with its summary and proposed action items](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/board-governance-rls-demo/docs/main.webp)

## Try it

1. Pick **Maya Chen**. Press **Show my authenticator code**, then **Sign in**.
2. Open the Q4 board meeting and press **Generate minutes**. Four action items appear, each with a line number you can press.
3. Press **Accept** on one item and **Undo** to return it. Open **Audit log** to see both steps.
4. Press **Try to read it** under the cross-tenant probe. The other organisation's meeting is reported as not found.
5. Open **Security sheet** and **Eval** to see the probes and the extraction scores.

## Screens

| Screen | What it shows |
|---|---|
| Workspace | Sign in, meetings, minutes, action items, transcript and a paste box for chair or secretary |
| Security sheet | 27 access, role, login and log probes with expected and actual results |
| Audit log | The organisation's entries and whether the hash chain verifies, for the chair |
| Eval | Extraction compared with a hand-written answer key on five meetings |

## How the AI is kept honest

- **Code finds the action items, owners, dates and decisions.** The model is given up to four decisions and five action items, and asked only for a short summary. The limit: the rules follow set phrasings and miss others, such as "has taken on" or "Priya Raman, can you".
- **A model summary is checked before it is shown.** It needs a tag such as `[L5]`, and a tag in that form must name a real line. The limit: the words are not checked against the transcript.
- **A hidden meeting is reported as not found.** The check is made in the data layer for each signed-in user. The limit: this demo lists its people and some meeting ids without sign-in, so the probe can use them.
- **The audit log chains its entries by hash.** The limit: the hash has no secret key, and removing the newest entries is not detected.

![The security sheet with expected and actual results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/board-governance-rls-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Password and one-time code] --> R[Data layer with access rules] --> D[(SQLite in memory)]
  A --> M[Extraction rules] --> R
  M -. decisions and actions .-> G[Model gateway]
  P[Postgres migration] -. not used by the demo .- R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Demo store | SQLite in memory |
| Policies | A Postgres migration with row-level security, written for Supabase |
| Screen | One static HTML page |
| Model | Text built by code by default; a chat completions gateway if `LLM_GATEWAY_URL` is set |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and a shell that runs bash scripts.

```bash
cd projects/board-governance-rls-demo
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8040. `./run.sh pg` needs Docker. It applies the migration to a temporary Postgres and runs 18 probes and a log edit check.

## Technical details

- **Demo sign-in:** every account shares the password shown on the page, and the page hands out the one-time code. It is not real protection.
- **Workspaces:** data is held in memory under an id kept in your browser, and at most 40 are kept. Anyone with the id shares it.
- **Privacy:** with a gateway set, up to four decision lines and five action sentences, including pasted ones, go to it, with owner names, due phrases and your IP address.
- **Pasting:** 1 to 60 lines like `Name: text`; a line with no colon is skipped. An action the rules find, dated "by 31 November", makes **Generate minutes** fail.
- **Not included:** one-time code replay protection, key rotation, real Supabase sign-in or an outside security test.
