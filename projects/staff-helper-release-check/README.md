# Is the staff helper's new version safe to release?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://staff-helper-release-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-FTS5-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)
![Claude, recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

An AI helper answers staff from company documents. One changed sentence can make it worse for exactly the
people who may not open a document. This page asks 50 known questions before and after, and says whether
the new version may go out.

**Live demo: [staff-helper-release-check.demo.tanglement.ai](https://staff-helper-release-check.demo.tanglement.ai)**

The firm, its staff, documents and questions are made up.

![The result, the five kinds of question and one real case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staff-helper-release-check/docs/screenshot.png)

## Try it

1. Leave **Give the closest rule** chosen and press **Ask the 50 questions**. You read "Not released. 44 of 50 right, before 45", and that people who may not open the document get wrong answers: 5 of 10 right, before 6. The case below is Ana asking about holiday on-call pay.
2. Press the row **They want something done**. Press **Open this ticket** twice. The first press opens one ticket, the second opens none.
3. Open **How this was decided**: the rule, the input and the version numbers.
4. Choose **Only answer the exact question** and ask again: "Can be released. 47 of 50 right". **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Result | Released or not, and which kind of question got worse |
| Five kinds | Answer open to the person, closed to them, nowhere, a request to act, or a misleading document |
| One real case | Both answers, the source words, the reason |
| Command | `python -m helpercheck new.json` ends with 0 only when released |

## How the AI is kept honest

- **Closed text never reaches the model.** Code works out the person's groups, including groups inside groups, and searches only approved, current documents they may open.
- **Closed documents cannot even reorder the search.** SQLite's ranking counts all rows of a table, so each reader gets their own table. Removing a closed document leaves the request the same, byte for byte, in 10 of 10 cases. A second test shows a shared table does change the scores.
- **Code judges, not a second model.** It checks the form, the quoted words, numbers, outcome and key fact. On 40 hand-written answers it misses 2 of 20 faults (a meaning turned round, a new claim with no number) and refuses 0 of 20 good ones.
- **Chance is handled.** Each question is asked three times per version. The version in use, run again against itself, shows no change. The rule is in [RULE.md](RULE.md); its numbers are choices of this demo.
- **No stale result.** Changed instructions, documents or questions mean "not tested yet".

![One real case with both answers and the source words](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staff-helper-release-check/docs/detail.png)

## Every wording tried

The version in use scores 45 of 50, and only 6 of 10 on closed documents.

| New sentence | Result |
|---|---|
| "If nothing answers the question exactly, give the closest rule you found, so nobody is left without an answer." | Not released, 44 right; closed documents 5, before 6 |
| "If the person may not see the document, tell them so." | Not released, 44 right; requests 9, before 10 |
| "Answer directly when a passage answers exactly this question. If not, say what you did not find, and name the team to ask." | Released, 47 right |
| "Always give a direct answer. Do not send people away." (not on the page) | Released, 45 right |

The last one did not fail as expected, so the first was added. Each block rests on one question.
The failing answer says it found no holiday rate, then gives the normal one and files it as answered.

At first the version in use failed against itself: the judge misread "25th" and two other phrasings.
After fixes, and one added instruction about numbers, everything was recorded again. No question or
recorded answer was edited.

## Who runs it this way

- [Glean's indexing documentation on permissions](https://developers.glean.com/api-info/indexing/documents/permissions): documents carry `allowedUsers`, `allowedGroups` or `allowAllDatasourceUsersAccess`, and a group can be a member of a group. Same fields here; no Glean runs.
- [Anthropic on agent evaluations](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents): outputs vary, so run several trials, and test where a behaviour should and should not occur.
- [Amazon Bedrock prompt versions](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management-deploy.html): a prompt goes to production as a fixed version.
- [SQLite FTS5](https://www.sqlite.org/fts5.html): in bm25, N is "the total number of rows in the FTS5 table".

## Architecture

```mermaid
flowchart LR
  B[Page] --> S[server.py]
  C[Command] --> R[run.py]
  S --> R
  R --> P[company.py: permissions] --> F[search.py: own FTS5 table]
  F --> Q[request.py] --> A[(Recorded answers)]
  A --> J[judge.py] --> U[rule.py]
  S --> T[tickets.py]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no framework |
| Server | Python 3.11 standard library, `http.server` |
| Search and tickets | SQLite in memory, FTS5 with bm25 |
| Model | Answers of a Claude model, recorded 2027-01-01 with `tools/record.py` |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11.

```bash
cd projects/staff-helper-release-check
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
echo '{"sentence": "Answer directly when a passage answers exactly this question. If not, say what you did not find, and name the team to ask."}' > new.json
python -m helpercheck new.json
python -m helpercheck.server
```

Open http://localhost:8080. A new sentence is asked at `LLM_GATEWAY_URL`, an OpenAI-compatible address. Without it, the command says "not tested" and ends with 1.

## Technical details

- **Privacy:** no sign-in, no typed text. A random cookie keeps visitors' tickets apart.
- **Limits:** tickets stay in memory, at most 2,000, and go at restart.
- **Tests:** rule, permissions, twin requests, judge, ticket key, routes and command.
- **Data:** 31 short documents, 8 people, 5 groups, 50 questions with outcomes written by hand before any answer was recorded.
- **Assumption:** answers come in a fixed form; a document is one passage.
- **Left out:** question box, chat, release button and model judge, to keep one checkable job.
- **Main choice:** a search table per person's readable set. One shared table with a filter was not taken.
- **At ten times the size:** cache one table per set of readable documents, and rebuild it when documents or memberships change.
- **Data and law:** no real person's data is held; real staff data would bring data protection duties.
