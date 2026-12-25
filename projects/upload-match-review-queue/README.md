# Upload match review queue

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://upload-match-review-queue.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Services that accept files must check them against a list of known bad ones. This app
compares incoming files with such a list, retries temporary faults, and holds each match
until a person decides about it.

**Live demo: [upload-match-review-queue.demo.tanglement.ai](https://upload-match-review-queue.demo.tanglement.ai)**

All images are generated abstract patterns, and all senders are invented. There is no upload box.

![A match waiting for review, with the two patterns side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/upload-match-review-queue/docs/main.webp)

## Try it

1. Press **Send the sample batch**. Ten deliveries arrive. Some go to review, some are cleared, two end in dead letter and one repeat is ignored.
2. Under the first match, press **Confirm match** without claiming it. It is refused.
3. Press **Claim it**, change **You are** to the other reviewer, and press **Claim it** again. It is refused. Switch back and press **Confirm match**.
4. In the file list, press **Replay** on the row that reads "storage returned 503". It goes to review.
5. Press **Check the chain**, then **Edit a copy, then check**. Last, press **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Send a batch of uploads | Takes in the sample files and lists them with their state |
| Review the next match | Both patterns side by side, a short note, and the decision buttons |
| Audit trail | Lists logged events and checks the hash chain |
| How well does matching work? | Runs edited copies against the list and reports each rate |

## How the AI is kept honest

- **A person decides each match.** The server refuses a decision without a live claim or a written reason of 8 characters. Limit: reviewer names are not verified.
- **The model only rewords a note.** It gets the match facts as text, not the picture. Code drops a reworded note that uses certain verdict or file-moving words, loses the item id or adds a digit group that the facts lack. Limit: other wordings, such as "remove", pass.
- **One claim holds an item.** While a claim lasts, another reviewer is refused. Limit: time here is a counter that moves with actions, so a claim does not run out while you wait.
- **The chain check finds a plain edit.** Entries are chained by hashes. Limit: the hashes use no key, so an edit with recomputed hashes, or a cut-off end, passes.
- **Missed edits are reported.** In the built-in test, cropped and mirrored copies are not matched, and 2 of 300 unlisted patterns are flagged. Limit: these are generated patterns, not photographs.

![The eval table, with the edits that are matched and those that are missed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/upload-match-review-queue/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> Q[Intake, retries, claims]
  Q --> M[File hash and image hash]
  M --> L[Known list in memory]
  Q --> C[Audit chain]
  A --> N[Note writer and check]
  N --> G[Chat-completions gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python, FastAPI, Pydantic, Uvicorn |
| Page | TypeScript and one static HTML file |
| Matching | Python standard library |
| Model | Optional, through a gateway |
| Data | No database |
| Tests | pytest |

## Run it

Needs Python 3.11 or later and Node.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/upload-match-review-queue
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
npx -y -p typescript@5.6.3 tsc -p web/tsconfig.json
pytest -q
uvicorn reviewqueue.api:app --port 8080
```

Open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` first. The request carries no API key and no model name, so the gateway must supply them. Without it, the note is written by rule and labelled so.

## Technical details

- **Matching:** a file hash finds exact copies. A 64 bit image hash finds near ones, up to 10 bits apart. An index compares only listed items that share part of the hash.
- **Retries:** up to four attempts per run, with waits of at least 2, 4 and 8 simulated seconds. **Replay** starts a new run. The sample plants the faults.
- **Repeats:** a valid delivery that reuses a sender and key is ignored, even if its content differs.
- **Privacy:** when a model is set, the app sends the gateway the match facts and, if a forwarded-for header is present, the first address in it.
- **Limits:** state is in memory, in a workspace tied to an id the tab keeps, so a restart loses it. At most 100 workspaces are kept. A gateway reply of an unexpected shape can fail the note request.
