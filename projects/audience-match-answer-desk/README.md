# Audience match and answer desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://audience-match-answer-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A marketing team has the same shopper in Salesforce, in HubSpot and in Adobe web data, and
needs one record before it sends anything. This app joins them, holds the doubtful matches
for a person, checks each nightly load, and answers questions from the project documents.
It is built for the data engineer who has to deliver that to a client.

**Live demo: [audience-match-answer-desk-demo.tanglement.dev](https://audience-match-answer-desk-demo.tanglement.dev)**

The retailer, its people and its documents are invented.

![Customer counts and three matches waiting for a decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/audience-match-answer-desk/docs/customers.webp)

## Try it

1. Under **Needs a decision**, press **Same person** on the first card. **matches to decide** drops from 3 to 2 and **known customers** from 43 to 42.
2. Press a name in the **Customers** table. **Joined because** shows the rule behind each record. Set **Viewing as** to **Data steward (full)** to see unmasked email and phone.
3. Press **Run tonight's load**, then open **Nightly load**. The new file has 3 rows set aside with a reason and 7 replayed rows that were ignored. One test warns.
4. Open **Ask the documents** and press **What is the estimate for phase two identity resolution?** A client user gets no answer. Set **Reader** to **Agency team** and press **Find passages**.
5. Type `What is the media budget for March and April?` and press **Write an answer**. A small model may take up to 30 seconds.

## Screens

| Screen | What it does |
|---|---|
| Customers | Unified customers, the rule behind each join, matches to decide, masking by role |
| Nightly load | Rows received against rows loaded, rows set aside, and dbt test results |
| Ask the documents | Search over project documents, a cited written answer, and a retrieval score table |

## How the AI is kept honest

- **A written answer has to cite the passages it was given.** A reply with no citation, a citation out of range or a number missing from the passages is thrown away. It does not check the meaning of the words.
- **A weak match is refused before the model is asked.** The rule is shared words with the best passages, so a question worded very differently from the documents can be refused.
- **A client user's search skips agency documents.** The filter runs before ranking. The reader is a switch on the page, not a sign-in.
- **The retrieval choices are scored on the screen.** Three ways of chunking and three of searching run against labelled questions. The set is small and was written alongside the documents.

![A written answer with its cited passages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/audience-match-answer-desk/docs/ask.webp)

## Architecture

```mermaid
flowchart LR
  S[Salesforce contacts] --> R[(Landing tables)]
  H[HubSpot contacts] --> R
  A[Adobe web hits] --> R
  R --> D[dbt models and tests]
  D --> W[(DuckDB)]
  W --> API[FastAPI]
  API --> UI[React]
  L[Project documents] --> X[Chunk, BM25, vector] --> API
  API -.-> M[Model gateway]
```

dbt runs when the container is built: once after the first load, then again after the second
load lands on top of it. The button on the page switches between those two results.

## Stack

| Part | Used |
|---|---|
| Models and tests | dbt with DuckDB, including an incremental model for web hits |
| API | Python, FastAPI |
| Page | React, TypeScript, Vite |
| Search | BM25 and TF-IDF with SVD, written with numpy, merged by rank |
| Snowflake | [deploy.sql](snowflake/deploy.sql) sketches Snowpipe, a stream, a task, masking and Cortex Search. It has not been run |

## Run it

Needs Docker.

```sh
docker build -t audience-desk . && docker run -p 8080:8080 audience-desk
```

Then open `http://localhost:8080`. Without `LLM_GATEWAY_URL` the app searches and quotes, and writes no answer.

## Technical details

**Matching.** Records join on the Salesforce id carried by HubSpot, the same email or phone with the same
surname, or a web sign-in with a known email. A shared email or phone with a different surname
waits for a decision. A web visitor is attached to a single record, so a sign-in does not merge a shared mailbox.

**Consent.** An opt-out on any joined record stops email.

**Privacy.** The analyst view is masked on the server. The role switch is open to any visitor
because the data is invented. Decisions stay in your page and are sent with each request.
A written answer sends your question and three passages to a model gateway.

**Tests.** `pytest` builds both warehouses and checks the joins, masking, consent, the load
reconciliation, the reader filter and the reply checks. `npm test` in `web` covers the page helpers.

**Not included.** A Snowflake account, Streamlit in Snowflake, Cortex, live connectors,
streaming sources, sign-in, and cost reporting.
