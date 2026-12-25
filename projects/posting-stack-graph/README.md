# Job posts to company technology map

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://posting-stack-graph.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![React](https://img.shields.io/badge/React-20232a?logo=react)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

Job posts hint at what a company runs and what it is about to build, but the wording is
noisy. This app turns posts into a table of companies and technologies, where a count in
the table opens the sentences behind it.

**Live demo: [posting-stack-graph.demo.tanglement.ai](https://posting-stack-graph.demo.tanglement.ai)**

All companies and posts are invented.

![Companies starting an AI project, with a count per technology and the posts behind one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/posting-stack-graph/docs/main.webp)

## Try it

1. **GenAI initiative** is already selected. Click a technology count next to a company to read its source posts, with the matched word highlighted.
2. Scroll to the sample post and press **Extract**. Rules answer first, with reasons for what they rejected, such as "go-to-market". Then a model reads the same post.
3. Press **Run both queries**. The full join and the pre-computed table return the same rows, each with its query plan and time.
4. Press **Page layout changed** or **Pagination loop**. The batch is marked as held back, and each failed check says what to do.

The model is a shared one, so its answer can be slow.

## What it does

The app is one page with these parts.

- **Accounts:** filter by project signal and technology, see up to 12 companies, and open up to 6 posts behind a count.
- **One post:** technologies and project signals found by rules, beside the model's claims.
- **Query speed:** the same question answered from the raw tables and from a rollup.
- **Source checks:** volume, how many posts name a technology, and how many are unique.

## How the AI is kept honest

- **A model claim needs a quote from the post.** A claim with an empty quote, or with text that is not in the post, is dropped. The match ignores capital letters and word edges, and a missing value can slip through.
- **A technology claim needs its name, or a known spelling of it, in the quote.** For an unknown name, part of a longer word is enough. A project claim's quote is not checked for supporting it.
- **A new name is not checked for being a technology.** If the quote contains it, it is kept, so a person should review names the list does not know.
- **Rules answer without the model.** If the model is missing or its reply cannot be read, you still get the rule results. The model's claims are not added to the company table.

![Rule results beside the model's claims for one job post](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/posting-stack-graph/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Post generator] --> E[Extraction rules] --> S[(SQLite)]
  S --> A[FastAPI] --> W[React page]
  W -->|one post| A
  A --> M[Model gateway] --> V[Quote check] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | TypeScript, React, bundled with esbuild |
| Data | SQLite with a rollup table |
| Model | A gateway with a chat completions API |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Node. `LLM_GATEWAY_URL` is optional.

```bash
cd projects/posting-stack-graph/web
npm install
npm run build -- --outfile=../src/stackgraph/static/app.js
cd ..
pip install -e ".[dev]"
pytest -q
uvicorn stackgraph.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Data:** 30,000 posts from 120 companies, generated from a fixed seed and opened read only.
- **Counts:** the company table and the posts behind it come from the same extraction rows. The numbers in the technology list are company counts and do not open posts.
- **Rules:** a list of known names with their spellings. Go, React and Spark must be capitalised as written.
- **Source checks:** the four batches are simulated. Even the healthy one is not added to the data, whatever the page says about publishing.
- **Privacy:** with a model configured, the post you type is sent to it. The app does not store the post.
- **Tests:** pytest covers extraction, the quote check, the rollup, the batch checks and the API.
- **Not included:** collecting real job posts and sign-in. A real service would likely use a database server instead of one file.
