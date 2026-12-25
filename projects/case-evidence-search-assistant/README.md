# Case Evidence Search Assistant

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://case-evidence-search-assistant.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Someone reviewing a case needs to know what the papers say and where they say it. This app
answers questions about a small case file, shows the passage behind each answer, and can
reply "Not found".

**Live demo: [case-evidence-search-assistant.demo.tanglement.ai](https://case-evidence-search-assistant.demo.tanglement.ai)**

The case, people, numbers and addresses are invented.

![An answer next to the passage it cites](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/case-evidence-search-assistant/docs/main.webp)

## Try it

1. Press **When did the alarm first trigger?** You see a correction giving 21:47, then the older 21:40 marked "amended by RPT-1S", with the passage highlighted.
2. Press **Who is the van registered to?** The answer is tagged as coming from a scan.
3. Press **What was the suspect's blood alcohol level?** It reads "Not found". Open **Review queue** to see the question listed.
4. Open **Redaction & audit** to see what was masked and the log of actions.
5. Open **Eval** to see the scores and whether the regression gate passes.

## What it does

| Part | What it does |
|---|---|
| Ask the case file | Takes a ready or typed question and lists cited answers with **Approve** and **Correct** |
| Source document | Shows a page with the cited text highlighted |
| Timeline | Lists times written as hours and minutes, with their source, skipping one right after "not" |
| Review queue | Holds unanswered questions for a person to resolve or dismiss |
| Redaction & audit | Lists what was masked and recent log entries |
| Eval | Scores a hand-written answer key |

## How the AI is kept honest

By default no model is used: the app copies passages from the file. A model is optional.

- **A shown answer points to text that is on the page.** The app compares the quote with the page at the saved position. Limit: with a model, its own sentence is shown and is not compared with the quote.
- **Without a model, a weak word match gives "Not found".** A passage must share enough of the question's words. Limit: a shared word is not meaning. "When did the alarm company call?" returns the trigger time, not the call.
- **Some identifiers are masked before indexing.** Patterns replace email addresses, dashed SSNs, phone numbers written like 555-014-2297, a date written like "DOB 04/09/1971" and an address written like "lives at 41 Mill Street". Limit: names stay, and so do other forms, such as ten digits run together.
- **A corrected figure is flagged.** The older passage is marked, and without a model it is listed after the others. Limit: the amended phrase is listed by hand in the case data, not detected.
- **The log is hash-chained.** Editing the details of a stored entry breaks the check. Limit: the hash has no key, so someone with the database file can rewrite it. Entries cut from the end go unnoticed, and there is no sign-in.

![The review queue with an unanswered question](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/case-evidence-search-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> Q[Search: word score and hashed vectors]
  Q --> C[Masked case text in memory]
  Q -.->|question and passages| M[Optional model]
  M --> V[Quote check]
  Q --> V
  A --> D[(SQLite queue and log)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Search | BM25 and hashed word vectors, merged by rank |
| Queue and log | SQLite |
| Page | One HTML file with inline script |
| Model | Optional chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest, plus a Playwright walk script |

## Run it

Needs Python 3.11 or newer. Then open port 8080 on your machine.

```bash
cd projects/case-evidence-search-assistant
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn casefile.api:app --port 8080
```

If you pick the model option, set `LLM_GATEWAY_URL` to your own server that answers `/v1/chat/completions`. Without it, the app calls a shared default address.

## Technical details

- **Model option:** the question, up to six masked passages and the visitor's address are sent out. An unreachable server or a plain text reply leads to the built-in answer. Some other malformed replies cause a server error.
- **Privacy:** the queue and log are shared by all visitors. Type made-up text only.
- **Review:** resolving needs a span that exists on a page. The typed answer is not checked against it.
- **Data:** eight invented documents are written into the code. The scanned note is prepared text, and no image reading runs.
- **Eval:** the key was written with the data, so it guards against regressions and is not a benchmark.
- **Storage:** the queue and log go to a SQLite file whose path `CASEFILE_DB` can set.
- **Not included:** image reading, user accounts and real case files.
