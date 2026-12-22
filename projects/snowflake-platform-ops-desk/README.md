# snowflake-platform-ops-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://snowflake-platform-ops-desk-demo.tanglement.ai

![cost findings for a warehouse, with the repaired settings beside the input](docs/screenshot.png)

The people who run a company's Snowflake data warehouse have to keep it safe and affordable, keep copied data correct and stop risky changes before they go in. This demo checks a short description of each, lists what is wrong and writes the statements that would fix it. All accounts and data are invented, and no statement is ever run.

## Try it
1. Press **Account: cost leak**, then **2. Run the review**. It reports no resource monitor, a slow auto-suspend and an oversized warehouse, then shows the SQL to review.
2. Press **Account: open access, PHI exposed** and run it. A comment in the text says it was already audited; the open network, missing MFA, extra admins and unmasked birth date are still reported.
3. Press **Replication: a day is short** and run it. One day is missing rows, and the fix is a `MERGE` for that day only.
4. Press **Review: a junior's risky change** and run it. Five changes give five findings.
5. Press **Run eval**. It shows precision and recall for each kind of finding on labelled samples.

The model step uses free models and can be slow. Its note is a draft that may be weak or wrong; the findings and fixes above it come from code. When the small fallback model answers, or a note says the work is already done, code writes the note instead and the page says so.

## Why it is built this way
- Findings, fixes and statements come from tested rules. A fix the model names that code did not find is rejected and listed.
- Row counts are not enough: a day can match on count and differ in content, so each day's hash is compared too.
- If the model is missing or busy, the rule table orders the fixes and the page says so.

## Technical details
- Python 3.11, FastAPI, no database. Inputs are INI text.
- `domain.py` holds the account, replication and change-review rules and the SQL, `engine.py` check, model, validation, fix, re-check and evaluation, `llm.py` the model call.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the rule table is used.
- Tests: pytest on labelled findings, fix convergence, plan validation, injected text, the backfill statements and the API, run in CI.
- Not included: a Snowflake connection, reading real account metadata, sign-in.

```sh
docker build -t snowflake-platform-ops-desk . && docker run -p 8080:8080 snowflake-platform-ops-desk
```
