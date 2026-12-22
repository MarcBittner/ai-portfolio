# coverage-lineage-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://coverage-lineage-pipeline-demo.tanglement.dev

![published coverage rows with one row traced back to its source line](docs/screenshot.png)

Insurance carriers send policy coverage in different shapes, and the teams that use it need one answer they can check. This demo turns three feeds into one coverage record, holds back bad rows, and traces every published value to its source line. All policies are invented.

## Try it
1. Open the page. The top card shows 10 records in, 7 published and 3 rejected, with the rule that rejected each.
2. Under **2. Published coverage**, click the first row. You see the raw record and its hash, then each field with the raw value and the step that changed it.
3. Under **Reference data as of**, press **2026-06-01**. The same raw code now maps to a different coverage type on policy C-5500, and the row shows reference version v2.
4. Under **3. Rejected at the quality gate**, click policy A-1002. Its limit is negative.
5. Under **4. Change the contract safely**, press **Add optional field "naic_code"** (compatible), then **Rename limit_usd to limit** (breaking, with the reasons).

## Why it is built this way
- Code mappings are dated, because the meaning of a carrier's code can change and old policies must still read correctly.
- A row that fails a quality rule is not published. It stays visible with the reason.
- The published shape is a versioned contract, so a change that would break a consumer is found before release.
- Lineage is stored per field, so "where did this limit come from" has a direct answer.

## Technical details
- Python 3.11, FastAPI, pydantic, SQLite from the standard library, one static page.
- The pipeline (ingest, normalise, check, publish) reruns on every request from the raw CSV-style, JSON and ACORD-style feeds.
- API: `GET /api/coverage`, `/api/trace/{id}`, `/api/quality`, `/api/contract`, `/api/reference`, `POST /api/contract/check`.
- Tests (pytest) cover rejections and reasons, dated mappings, tracing of every published value, format parsing and the contract comparison.
- Not included: real carrier feeds, a scheduler, a production database, sign-in.

```sh
cd projects/coverage-lineage-pipeline && docker build -t coverage-lineage-pipeline . && docker run -p 8080:8080 coverage-lineage-pipeline
```
