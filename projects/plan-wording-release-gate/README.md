# Plan Wording Release Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://plan-wording-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A benefits service desk wants an assistant that quotes employers' health plans to callers. The
costly mistake is an answer with a neat citation from wording that an amendment has replaced.
This app tests the assistant for each plan type, shows why it is wrong, and says whether it may go live.

**Live demo: [plan-wording-release-gate-demo.tanglement.dev](https://plan-wording-release-gate-demo.tanglement.dev)**

All employers, plan documents and questions are invented.

![The release check holding a build that would misquote 16 of 30 callers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plan-wording-release-gate/docs/screenshot.png)

## Try it

1. The first build is on hold: 16 of 30 callers would hear a wrong benefit. The question open below it was about February, and the assistant quoted an amendment that starts in April.
2. Press **Wording in force on the date of service**. Four questions are repaired and 12 are still misquoted, because tables were cut away from their column headings.
3. Press **By section and table row**, then **Hand the question to a person**. The build may go live with 29 of 30 right. The list shows the price: an MRI question now goes to a person because of the word "knee".
4. Open **Plan documents**, press **Load the amendment that arrived today**, then **Add to the library** and **Go to the release check**. The release is on hold again, because two test answers rest on replaced wording.
5. Press **Confirm answer** for E4 and for E5. The build may go live.

## Screens

| Screen | What it does |
|---|---|
| Release check | Runs 30 questions, gives a verdict for PPO, HDHP and EPO, compares with the build before, and writes a release record |
| Ask a question | Answers your own question for an employer, plan option and date of service, with its checks |
| Plan documents | Lists the documents and takes a pasted amendment or plan document |

## How the AI is kept honest

- **The date of service picks the wording.** `wording.py` works section by section and row by row. A restated plan document ends earlier amendments. If a later signed amendment starts earlier, the documents conflict and a person decides. It reads dates and section numbers, not legal intent.
- **A model may word an answer, not change it.** Its quote must stand in the passage. A number that the wording lacks, or a missing amount or listed condition word, gets the reply refused and the quoted rule shown. The check does not judge the rest of the sentence.
- **Silence goes to a person.** With **Hand the question to a person**, a subject word that is missing from the passage stops the answer. This also stops some good questions, and the check counts them.
- **Old test answers do not decide.** A test remembers the wording it was approved on. When an amendment replaces that wording, the test stops counting until someone confirms a new answer.

![The versions of one plan section with the date of service marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plan-wording-release-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: added documents and settings] --> A[FastAPI]
  A --> P[documents.py: sections and rows]
  P --> S[answer.py: cut, search, read, check]
  W[wording.py: what is in force] --> S
  S --> C[check.py: score and verdict]
  S -->|one question at a time| M[Model address, optional]
  M --> V[model.py: checks the reply] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Search | BM25 word search, written in `answer.py` |
| Screen | One HTML page and one JavaScript file, no build step |
| Model | An address that speaks the OpenAI chat format, optional |
| Tests | pytest |

## Run it

Needs Python 3.11.

```bash
cd projects/plan-wording-release-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn wordinggate.main:app --port 8080
```

To let a model word the answers, set `LLM_GATEWAY_URL` before the last command. `LLM_API_KEY` and `LLM_MODEL` are optional.

## Technical details

- **Privacy:** the server keeps nothing between requests. Added documents live in the browser tab and are sent with each request. Email addresses, phone numbers, dates, member numbers and names after a title such as "Member" are masked before the search and before a model sees the question. A name without such a title is not caught.
- **The test run uses no model.** Rules read the answers, so two builds can be compared. A model only words the answers on **Ask a question**.
- **What the score means:** the questions use the words of the plan documents, so 29 of 30 shows that the wording rules work. It is not an accuracy estimate for real callers.
- **Search:** equal scores go to the document loaded first. A piece holds 40 words in the first build.
- **Limits you can change:** the share of right answers and the wrong quotes allowed, for each plan type. At 95% the good build is held.
- **Input limits:** 10 added documents with 100,000 characters together, and 500 characters for a question.
- **Tests:** the expected wording for each date was read from the documents by hand. They cover amendments for one option, retroactive and future starts, conflicts, deleted sections, refused model replies and a dead model address.
- **Not included:** PDF or Word upload, sign-in, vector search, and a link to claims or eligibility systems.
