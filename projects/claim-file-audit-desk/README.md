# claim-file-audit-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://claim-file-audit-desk-demo.tanglement.dev

![claim file desk screen](docs/screenshot.png)

A claims operations lead at a public adjusting firm needs to know where every property claim stands without asking an adjuster. This desk moves each file from signing to settlement with a time limit on every stage, audits the files, scores each pod and adjuster, and answers team questions from the written standards. The firm, people, claims and figures are invented.

## Try it

1. Press **Reset sample data**, then click **Harbor Lane Bakery**. Press **Hand off to next stage**. It is refused: the estimate is not on file.
2. Press **Add Estimate**, **Hand off to next stage**, **Add Proof of loss**, **Hand off to next stage**. The package is now with the carrier, *Submitted within 30 days* rises and one fewer file is past its timer.
3. Click **Juniper Court HOA**, type a few words in **What was said** and press **Log contact**. The failed contact check passes and the *45-day audit score* rises.
4. Click **Orchard Packing Co** and press **Send to backlog** under a failed check. It appears under *Findings*. Press **Write weekly pre-read** for the review notes.
5. Under **Claims AI**, press **Ask**. You get an answer with the standard it came from. A small or slow model can take a few seconds.

## Why it is built this way

- A stage cannot close until its document is on file, so the recorded stage can be trusted.
- One database view decides every pass and fail. The cards, the scorecards, the CSV and the pre-read all read it, so they cannot disagree.
- Each finding is raised as a system fix or a coaching item, so it has somewhere to go instead of returning next month.
- The model only words answers from the written standards. Code rejects an answer that cites nothing or cites a standard it was not given, and then quotes the standard itself.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL. Scorecards are SQL views with `GROUP BY ROLLUP`.
- React 18 and TypeScript, built with Vite.
- `/api/scorecards.csv` opens in Excel or imports into Power BI.
- Model: Claude through the Messages API when `ANTHROPIC_API_KEY` is set, otherwise an OpenAI-compatible endpoint at `LLM_GATEWAY_URL`, otherwise the quoted standard. The screen names which one answered.
- Standards are found by word overlap, which suits a handful of documents, not a large library.
- Tests: pytest against a real PostgreSQL (stage gates, scorecard changes, citation checks, the Claude request shape) and Vitest for the screen logic.
- Data resets on restart and visitors share it. Not included: sign-in, file uploads, schema migrations.

```sh
docker build -t claim-file-audit-desk . && docker run -p 8080:8080 claim-file-audit-desk
```
