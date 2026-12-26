# Claim resend safety desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claim-resend-safety-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A clinic sends its insurance claims through a clearinghouse. When the line drops halfway, the billing
office does not know which claims arrived. Sending them all again makes duplicates. Waiting too long
misses the payer's filing limit. This desk reads the files that went out and came back, and says for
each claim whether it may go again and why.

**Live demo: [claim-resend-safety-desk-demo.tanglement.dev](https://claim-resend-safety-desk-demo.tanglement.dev)**

The clinic, patients, payers and claims are invented, and the clearinghouse is simulated.

![The desk before anyone asked: 28 claims without an answer, sorted by days left to file](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-resend-safety-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. 28 claims got no answer, and one of them has 1 day left to file.
2. Press **Ask the clearinghouse**. 14 claims had arrived, 9 never did, and 5 cannot be settled yet.
3. Press the button beside it, which now sends the 12 safe ones. The file arrives but the reply is lost, so the 12 claims go on hold. Press it again: nothing is sent.
4. Press **Ask the clearinghouse** again. All 12 had arrived. Then press **Move the clock on 4 hours** and ask once more to settle the last 5.
5. Open claim HV2042 under **Fix first**. A child is billed as if the parent's coverage were the child's own. Press **Suggest a fix** and **Apply this fix**.

## What it does

| Part | What it does |
|---|---|
| Claims | Seven groups: ask first, safe to send, send as correction, wait, fix first, decide by hand, with the payer. Nearest filing limit first |
| A claim | Opens to show each file it was in, what came back, and the clinic's other records beside the claim |
| When I send | The safe claims go in one file, or a choice of them. You also choose what the simulated line does |
| What happened | A log of each step, and the X12 files behind it |
| Check your own files | Applies the same rule to pasted 837, 999, TA1 and 277CA files |

## How the AI is kept honest

- **The model never decides on a resend.** Fixed rules in `decide.py` do that from the files. A model may only suggest one changed field for a claim that was turned back.
- **A suggested value must stand in the clinic's records.** The code compares it with the eligibility reply, the chart or the registration form. Any other value is dropped, and a fixed rule is tried. The limit: a wrong record gives a wrong suggestion.
- **A person applies it.** The claim changes only when someone presses the button. The page names the model or the rule behind it.
- **No reply is not a no.** A claim without an answer stays on hold. "We do not have this file" counts only when it was asked at least 4 hours after sending, as files can sit in a queue. The limit: 4 hours is this demo's setting.
- **An accepted claim that changed goes as a correction.** It carries frequency code 7 and the payer's claim number. The limit: not all payers take these.

![After asking: the claims that never arrived are safe to send](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-resend-safety-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> D[desk.py: ask, send, change]
  D --> S[(SQLite: files as sent and received)]
  D --> X[x12.py: reads and writes files]
  X --> R[decide.py: may it go again?]
  D --> C[clearing.py: simulated clearinghouse]
  A --> F[fix.py: suggests one change]
  F -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Storage | SQLite |
| Page | TypeScript, React 18, Vite |
| AI | Optional chat endpoint in `LLM_GATEWAY_URL`, called with httpx |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/claim-resend-safety-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
uvicorn resend.main:app --app-dir src --port 8080
```

## Technical details

- **Sending twice at once:** a send takes the database's write lock before it reads, and the file is on record before it leaves. A test presses send 20 times at once and finds one new file.
- **No stored status:** each answer is worked out from the files every time, so a late reply changes it.
- **Restart:** each visitor has a desk of their own. The browser keeps a copy and puts it back if the server lost it.
- **Without a model:** fixed rules cover member ID, diagnosis code, birth date and relation codes, and the page says why. `LLM_GATEWAY_KEY` and `LLM_MODEL` are optional.
- **Privacy:** pasted files are checked and not stored. With a model connected, a suggestion sends it the rejection and four fields of a sample claim.
- **Limits:** 60 files and 500 claims in one check, and 40 model calls in ten minutes for all visitors together.
- **Not included:** a real clearinghouse connection, eligibility requests, payment files (835), sign-in, and full checks of the 837 standard. It has been tried only on files made here.
