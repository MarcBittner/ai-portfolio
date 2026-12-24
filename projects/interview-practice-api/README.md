# Interview Practice API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://interview-practice-api-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

People who practise for job interviews need a large set of questions, a record of how they do, and
answers that stay hidden until they try. This app is the service behind such a site, with a page
that lets you press each part and see what comes back.

**Live demo: [interview-practice-api-demo.tanglement.ai](https://interview-practice-api-demo.tanglement.ai)**

All questions, learners, email addresses and answers are invented.

![A question search with its timing and cache state](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/interview-practice-api/docs/main.webp)

## Try it

1. Under **1 · Question bank API**, choose a topic and press **Search questions**, then press it again. The first press says "cache: miss" with a query time. The second says "cache: hit" and no database query.
2. Press **Run measurement**. It times the same search with and without an index on the 8,000 questions, and shows both results.
3. Under **2 · Practice sessions and learning progress**, press **Start practice session** and choose an answer. The page then says whether it is right, and a background job updates the progress table.
4. Under the third heading, press the first button, where one learner tries to read the session of another. The reply is 404, "session not found".
5. Press **Add a question as a learner**, which is refused with 403, and then **Read the audit log as admin**. The refusal is in the list, with the email address partly hidden.

## What it does

| Part | What it does |
|---|---|
| Question bank API | Searches questions by topic, difficulty and word, and times the search |
| Practice sessions and learning progress | Runs a practice round and shows progress by topic, with recent answers counting more |
| Access controls | Offers nine sample requests, allowed and refused, and shows the reply to each |

## Why it is built this way

- **Another learner's session looks as if it does not exist.** The reply is 404, so a curious user does not learn which numbers are in use. The demo passes are in the page source, so they show the rule and protect nothing real.
- **The right answer is held back until the learner answers.** Search results and open sessions leave it out. The admin who adds a question gets it back in the reply.
- **A second answer to the same item is refused.** The app looks up whether it was answered and replies with 409. The check and the save are two steps, so two answers sent at the same instant can both be counted.
- **Progress is worked out in the background.** The answer returns without waiting for it, and a failed job is tried three times. A job that was running when the app stopped is not picked up again. The next answer then does not start a new one for that learner.
- **Repeat searches come from memory for 30 seconds.** Adding a question clears the stored lists. Searches with a word skip this store, and each copy of the app would keep its own.

![A search in the question bank answered from the cache](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/interview-practice-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Pass and role check]
  I --> C[Rules for questions and sessions]
  C --> M[Short-term memory store]
  C --> D[(SQLite)]
  C -->|answer saved| J[Job table]
  J --> W[Background worker]
  W -->|progress| D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | One static HTML file |
| Data | SQLite, in one file |
| Jobs | A table in the same database and one worker thread |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. No keys and no database server.

```bash
pip install -e ".[dev]"
uvicorn practice_api.api:app --port 8080
```

Open port 8080 on your machine. Run the tests with `pytest -q`. Set `PRACTICE_DB_PATH` to choose where the database file goes.

## Technical details

- **Roles:** learner, reviewer and admin. A reviewer sees totals per topic and the audit log. Only an admin adds questions.
- **Privacy:** passes are stored as hashes, and email addresses are masked in the audit log. Visitors share the two sample learners, so your practice answers show up for others.
- **Data:** 8,000 questions in 10 topics and 3 levels, made from templates. They are good for testing the service, not for real practice.
- **Progress score:** an answer loses weight with age, by the formula 1 / (1 + days / 30).
- **Limits:** a session has 1 to 20 questions. The store holds 512 lists. Measured times depend on the machine.
- **Tests:** 16 tests cover search, access rules, input checks, sessions, jobs and progress. They pass.
- **Not included:** a real login, sign-up, sending email, and real interview questions.
