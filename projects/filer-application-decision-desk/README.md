# Filer Application Decision Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://filer-application-decision-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

An agency gives companies access to its filing system after reading a form and a notarized statement.
While an examiner decides, steps fail and filers send new documents.
This desk keeps each decision tied to the exact document that was checked, and can show it later.

**Live demo: [filer-application-decision-desk-demo.tanglement.dev](https://filer-application-decision-desk-demo.tanglement.dev)**

The filers, the notaries and the house rules are invented.

![An application ready for a decision, with each check next to the line of the document it used](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/filer-application-decision-desk/docs/screenshot.png)

## Try it

1. On Harbor Point, press **The filer sends a new document now**. Your page still shows version 1. Press **Approve**. The desk answers "Nothing was decided", because version 2 has not been read. Open version 2 with the button under that message: somebody else signed it.
2. Open Larkspur. Press **Lose the answer after the access number is saved**, then **Approve**. The step runs two times, and there is one access number.
3. Open Bluestem, which is held. Press **Run again from the failed step**. An examiner's token is refused. Press the offered button to go on as Support, and the run finishes.
4. Press **Rewrite an audit row**, then **Verify the whole trail**. The desk names the row that was changed.
5. Under **Send your own application**, change a name or a date and press **Send application**.

## What it does

| Part | What it does |
|---|---|
| What was checked | Eight checks, each with the form, the document line it used, and the reason |
| Decide on document version | Approve or return. An open point needs a written reason and a second examiner. After a return, the filer can send a corrected document |
| Break it on purpose | A new document, a lost answer, storage that is down, a step that oversteps |
| How it ran | Each step and try, with the error and the wait before the next one |
| Audit trail | Who did what, with a fingerprint of the form and document |

## Why it is built this way

- **A decision carries a token that belongs to one document version.** A new document stops the old run, and its token stops working. The two take turns in the database, so an approval and a replacement cannot both win. This ties the decision to the document on file, not to what the examiner read.
- **A repeated step finds its earlier work.** The access number is stored under the application, and a second try reads it back. This covers the steps in this demo. A step that sent mail would need its own guard.
- **The state machine file is what runs.** A small runner carries out `infra/state-machine.asl.json`, with its retries and error paths. A field it does not know stops the start. It is not the AWS service: waits are written down instead of slept, and time limits are not enforced.
- **Each step is held to its policy.** Before a step touches the bucket or the database, the desk looks up the action in `infra/template.yaml`. Here Python does the refusing, where AWS would use IAM.
- **The audit trail shows a rewrite.** Rows are chained by hash, and the documents behind decisions are hashed again. Somebody who recomputes the whole chain, or cuts off its last rows, is not caught. That needs a copy kept elsewhere.

![The approval refused, because a second document arrived after the first was checked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/filer-application-decision-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page] -->|token with scopes| A[FastAPI]
  A --> D[Desk: submit, replace, decide, run again]
  D --> M[Runner for the state machine file]
  M --> S[Five step functions]
  S --> P[Policy check from the template]
  P --> Q[(SQLite: versioned documents, runs, audit)]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11, FastAPI, Pydantic, access tokens with PyJWT |
| Pipeline | Amazon States Language file and an AWS SAM template, read with PyYAML |
| Data | SQLite, in place of the bucket and the database named in the template |
| Page | JavaScript modules and CSS, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn filerdesk.main:app --port 8080
```

Then open port 8080 on this machine in a browser.

## Technical details

- **Privacy:** no sign-in. A random room name in the browser keeps each visitor's applications apart. What you send is stored until a reset, a restart, or until 200 newer rooms push it out.
- **Tokens:** `/v1/token` gives a role to whoever asks, so a visitor can try each side. The scopes behind the roles are enforced. A real desk would accept tokens from its own identity provider.
- **Limits:** 30 applications in a room, 25 runs for one, 64 KB for a request. Statements are plain text in the shape of the sample. There is no scan or PDF reading.
- **Restart:** the database is made new at each start, with the samples dated back from today.
- **Not included:** the template has not been deployed. The code that would call AWS, and a template for the API itself, are not written.
