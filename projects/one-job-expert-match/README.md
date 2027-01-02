# Who has really done what this contract asks for?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://one-job-expert-match.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A company bidding for a government contract must name people who have really done each kind of work asked for.
One person's history can hold every right word without one job that meets all the conditions.
This app checks job by job, shows the proving sentence, and says "nobody" only after looking at every job.

**Live demo: [one-job-expert-match.demo.tanglement.ai](https://one-job-expert-match.demo.tanglement.ai)**

Made-up agency, solicitation and people. Nothing is sent.

![One open requirement with the two closest people and what each lacks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/one-job-expert-match/docs/screenshot.png)

## Try it

1. Press **Find the experts**. It reads "4 of 5 requirements covered. Nobody has done number 2." Two people are shown with the one condition each lacks.
2. Open **1. Migration Lead** and press **Dana Ruiz**. A chain runs from person to job, office, department and kind of work. A fourth person is marked "Held: a person must decide".
3. Press **Draft invitation**, then **Copy text**. The draft names no agency and asks for nothing that is not public.
4. Choose **Amendment 1**. All five are covered. Choose **Amendment 2**: "Nobody has done numbers 1 and 2", and the draft is marked as written for the older text.

## What it does

| Part | What it does |
|---|---|
| Find the experts | Runs five requirements against 210 jobs of 60 made-up people |
| Open requirement | Its sentence, the two closest people and what each lacks |
| Covered requirement | Up to three experts, most recent work first, with the proving words marked |
| Read these yourself | Jobs the search puts high where nothing proves the work |
| How often is it wrong? | A check against answers written by hand |
| Read the solicitation | The full text |
| Start over | Brings back the first visit |

## Why it is built this way

- **The unit is one job, not one person.** Each condition is checked against one fact of one job. Years may add up, but only over jobs that meet the rest, and a shared month counts once.
- **The graph answers "a health agency".** People, jobs, offices, departments and kinds of work are nodes and links in SQLite. A recursive query walks from an office to its department, and from a narrow kind of work to a broader one, never the other way.
- **"Nobody" needs proof.** Keyword and meaning search only order jobs. The decision looks up the facts of all 210.
- **Every quote is checked by code.** A Claude model read the texts beforehand. A fact or requirement whose sentence does not stand letter by letter in its source is thrown out.
- **An amendment needs no new reading of the jobs.** Facts are kept per job.

![An amendment changes one requirement and marks old and new words](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/one-job-expert-match/docs/detail.png)

## Measured

Right answers for 40 requirements from 8 made-up solicitations were committed in `2d2ca0ae4` (branch `claude/portfolio-demo-app-fkjkmg`), before the reading and matching code. Rules and word lists were written against the first four. On the other four (20 requirements) the run names nobody wrongly and misses nobody. With the same facts looked up across a whole profile, 8 of the 20 would name someone who never did it. Of 34 right jobs, the first 30 search results hold 34 by keywords, 33 by meaning and 34 by both.

Read this with care: one author wrote texts, answers and rules. Trap tests name some people in the held-out four; no decision rule changed after they first ran.

## Who runs it this way

- [OpenSearch nested fields](https://docs.opensearch.org/latest/mappings/supported-field-types/nested/): use them when conditions must match within the same object; `inner_hits` shows which one matched.
- [OpenSearch rank fusion](https://docs.opensearch.org/latest/search-plugins/search-pipelines/score-ranker-processor/): reciprocal rank fusion in a hybrid search, constant 60 by default.
- [pgvector](https://github.com/pgvector/pgvector) searches exactly by default, and says an approximate index trades some recall for speed. It also names combining full-text search by reciprocal rank fusion.
- [PostgreSQL recursive queries](https://www.postgresql.org/docs/current/queries-with.html) are for tree-structured data; [SQLite FTS5](https://www.sqlite.org/fts5.html) ranks keywords with bm25.
- [Citations in the Claude API](https://platform.claude.com/docs/en/build-with-claude/citations) return the exact passage behind a claim. Here our own code does that check.
- Terms: [authorization to operate](https://csrc.nist.gov/glossary/term/authorization_to_operate), [high-impact system](https://csrc.nist.gov/glossary/term/high_impact_system).
- [FAR 15.206](https://www.acquisition.gov/far/15.206): an agency amends the solicitation when its requirements change. [FAR 15.305](https://www.acquisition.gov/far/15.305) weighs how current a bidder's record is, the reason recent work goes first here. [FAR 3.104-3](https://www.acquisition.gov/far/3.104-3) bars disclosing or obtaining bid information before award, the reason for "held".
- Counting a shared month once is borrowed from a [rule for federal hiring](https://www.opm.gov/policy-data-oversight/classification-qualifications/general-schedule-qualification-policies/).

The page gives no legal advice.

## Architecture

```mermaid
flowchart LR
  T[Made-up texts] -->|read beforehand| J[Saved readings]
  J --> C[corpus.py: check quotes]
  B[React page] --> A[FastAPI]
  A --> E[engine.py: decide]
  C --> E
  E --> G[(SQLite graph)]
  E --> S[search.py: FTS5, LSA, rank fusion]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, built with esbuild, build committed |
| API | Python 3.11, FastAPI, Uvicorn |
| Graph and keywords | SQLite with `WITH RECURSIVE` and FTS5 bm25 |
| Meaning search | Latent semantic analysis, fitted with scikit-learn, not an embedding model |
| Merging the two | Reciprocal rank fusion, constant 60 |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/one-job-expert-match
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
(cd web && npm ci && npm run build)
sh start.sh
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no stored choices, no call to a model or other service while running.
- **Limits:** "held" means the person recently helped the same office write a request; code cannot tell whether it was this one.
- **Data:** all made up. The prompts and answers are in `data/`.
- **PostgreSQL:** `production/schema.sql` holds one row and one vector per job. With pgvector on PostgreSQL 16, the 20 held-out requirements gave the same people. That test is skipped where no such database is given.
- **OpenSearch:** the mapping with nested jobs and the example query in `production/` were not run.
- **Assumptions:** "present" is January 2027; both end months count.
- **Left out on purpose:** pasting your own solicitation, sending mail, booking or paying a call, a score for a person, sign-in, writing the bid, a search box, a dashboard, a comparison with a real product.
- **Main choice:** facts read once, decisions by code. Not taken: asking a model at every press.
- **At ten times the size:** a database server, facts indexed by kind, and an approximate index for ordering only.
- **People's data:** real job histories would need legal review on consent, access, correction, deletion and storage place. None is done here.
