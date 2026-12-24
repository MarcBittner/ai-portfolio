# funding-docket-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://funding-docket-desk-demo.tanglement.dev

![funding docket screen](docs/screenshot.png)

Before a homeowner can be funded, someone has to open the mortgage payoff letter, the insurance policy and the tax bill, compare each with the file, and chase what is wrong. This desk does that reading and comparing. Clean documents clear themselves, and a person only sees the ones that need judgment, with the reason. It also shows which open files a rule change would hit before anyone makes it. The homeowners, companies and documents are invented.

## Try it

1. Press **Reset sample data**, then **Read 23 new documents**. You see 3 files ready to fund, 4 needing review, 1 waiting on documents, and 18 of 22 documents cleared with no hand work.
2. Press **HF-2042**. Its payoff letter expires before the funding date. Press **Load: New payoff letter for HF-2042**, then **Read and check**. The file becomes *Ready to fund*.
3. Press **HF-2048**. Its insurance letter is written in plain sentences, so a model proposed the values and nothing counts until you confirm. Type a reason in **Reason to accept** and press **Accept**. The file becomes *Ready to fund*. If no model answers, the screen says so and the same step works.
4. Under **Change a rule: see who it hits first**, set **Days insurance must outlast funding** to 90 and **Highest combined loan-to-value (%)** to 75. Press **Preview impact**. It names 3 files that would go back to review, with the reason for each. Nothing changes until you press **Apply rules**.

## Why it is built this way

- Documents with labelled lines are read by code, not a model. In testing, a small model reported the current tax instalment as the past-due amount. The number was on the page, so checking that alone did not catch it.
- A model reads only wording the code does not know. Its values must appear in the document, and a person still has to confirm them.
- A file's stage is worked out from its documents and the rules in force, never stored. The rule preview is the same calculation with different numbers, so it cannot disagree with what happens on apply.
- The same document delivered twice is stored once. A unique key in the database does this, so a repeated delivery cannot create a second condition.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL.
- React 18 and TypeScript, built with Vite.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL (clearing, duplicates, reviewer actions, rule preview, model handling) and Vitest for the screen logic, both run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, unfamiliar documents go to a person unread.
- Not included: sign-in, file upload or scanned images (documents are text), outside title or county systems, schema migrations.

```sh
docker build -t funding-docket-desk . && docker run -p 8080:8080 funding-docket-desk
```
