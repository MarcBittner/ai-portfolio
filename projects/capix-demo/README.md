# Private Company Intent Search

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js](https://img.shields.io/badge/Next.js-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)

An investor types a plain sentence, such as "cybersecurity companies that have raised a
series A", and gets a ranked list of companies. Facts link to a source page,
with that page's date. What no page states is marked as not found.

There is no live demo. Run it on your own computer with the commands under Run it.
All companies, reports, job postings and spreadsheet rows are invented.

![Ranked companies with sourced facts and an opened source passage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/capix-demo/docs/main.webp)

## Try it

1. Press **1. Run the intent query**. A ranked list appears, labelled **Rules engine (no model)**. The last company in the list has a dashed chip for its funding round that ends in "not found".
2. Press **2. Open a chip's source**. The source page opens on the right with the matching passage highlighted and its date.
3. Press **3. Open a living profile**. The top company shows a freshness label, a field table with sources and confidence or "not found", a section on what changed, and a timeline.
4. Press **4. Upload the 20-row CSV**. The summary counts 27 fields filled, 8 in review and 4 not found. Under the table, each open item has **Correct** and **Reject** buttons.
5. Press **5. Switch to Fund B**. You see Fund B's own list of three companies instead of the rows you uploaded. Open **Audit log** to see its own entries and "Hash chain verifies".

## Screens

| Screen | What it does |
|---|---|
| Intent search | Ranks companies for a sentence about sector, latest funding round, city (written after "in") or hiring |
| Living profile | One company's fields, sources, website changes and timeline |
| CRM enrichment | Fills blank `stage` and `hq` columns in a CSV and queues doubtful fields |
| Audit log | Lists searches that ran, uploads, filled and queued fields and review decisions, each hash linked to the one before |

## Why it is built this way

- **A fact read from a source carries that source.** Code checks source text for the sector, reads headquarters and funding rounds from it, counts recent job postings, and keeps a source and date. Limit: correcting a value by hand keeps whatever source link the field had.
- **A missing fact is shown as not found.** A company whose sources state something different is left out. One with no statement stays, below those that meet each criterion. Limit: an unusual wording, or a job posting over 90 days old, reads as not found.
- **A model only proposes what to look for.** The optional button sends your sentence to a model gateway, when one is set. Code drops unknown fields and unlisted sectors or cities, then does the matching itself. Limit: code cannot tell whether the model understood your sentence.
- **Doubtful spreadsheet fields wait for a person.** A blank field is filled when its confidence is 70% or more; otherwise it goes to the review queue. A partial name match lowers confidence. Limit: a partial match can still pass, so check the matched name shown in the row.

![Review queue for spreadsheet fields that were not filled](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/capix-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[React screen] --> API[Next.js route handlers]
  API --> P[Parser, fact patterns, ranking]
  P --> U[(Generated sources)]
  API --> S[(Review queue and audit log in memory)]
  API -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript |
| App and API | Next.js route handlers, React 19, TanStack Query |
| Text ranking | Scores from shared words and hashed trigrams, used as a small bonus |
| Tests | Jest |

## Run it

Needs Node (the `Dockerfile` uses Node 22). Then open port 3000.

```bash
npm ci
npm test
npm run dev
```

## Technical details

- **Data:** `lib/universe.ts` generates 40 companies in 6 sectors, 40 website pages, 8 investor reports and 60 job postings, the same on each start.
- **Confidence:** a website starts at 0.92, a report 0.88 and a job posting 0.8; a second source for the same round adds 0.05. A source more than 400 days old counts for less.
- **Ranking:** companies that meet each criterion come first, then by score.
- **Separation:** the page sends the chosen fund and a visitor id with its search and workspace requests. This is not authentication: anyone who sends another fund's name and visitor id gets that data.
- **State:** the queue, uploaded rows and audit log are held in memory and are lost on restart. The oldest can also be dropped once many visitors have uploaded. **Reset this session** clears them for the current fund; Fund B's three starting rows then load again.
- **Audit:** the server rechecks the hash chain when the log is read.
- **Model:** set `LLM_GATEWAY_URL` to use it. It is given 8 seconds; on an error or a timeout the rules engine is used. In rules mode, a sentence with no sector, stage, city or hiring word is refused.
- **Upload limits:** a `name` column, at most 200 rows and 20000 characters.
- **Not included:** a crawler, real company data, real sign-in and a database.
