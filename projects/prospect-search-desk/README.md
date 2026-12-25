# Prospect Search Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://prospect-search-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)

A salesperson wants a list of the right buyers without learning a search form.
This app takes a question in plain words, shows the filter it built from it, and lists
contacts that fit.

**Live demo: [prospect-search-desk.demo.tanglement.ai](https://prospect-search-desk.demo.tanglement.ai)**

The 150,000 contacts and their companies are invented. There are no email addresses, only an email status for each.

![A plain question, the filter built from it and the matching contacts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prospect-search-desk/docs/main.webp)

## Try it

1. Open the page. A sample question runs on its own. Read the line that says who built the filter, and the filter under it.
2. Press "engineering managers at enterprise healthcare companies" and wait for the new filter and rows.
3. In the extension section, press **Ben Chen** to see a matching record, then **Zed Nobody** to see "No match".
4. In the concurrency section, press **Run** and read the latency figures.

## What it does

| Part | What it does |
|---|---|
| Ask | Turns a question into a filter, then shows the total, up to 20 rows and counts by group |
| Extension panel | Shows the record that matches a sample profile, with email status and a confidence score |
| Concurrency check | Queues up to 100 simulated searchers on the server and reports search latency |
| Browser extension | A popup in `extension/` that reads a page's name and company and asks the live demo |

## How the AI is kept honest

A model is used when a gateway is configured. Without one, or when it fails, a rule parser builds the filter.

- **A model answer is checked before use.** A model filter that matches no contact is set aside, the rules take over and the page says so. A filter that is kept can still miss what you meant.
- **You can see the filter.** The page shows the filter and whether the model or the rules wrote it, so you can judge the list.
- **One query is checked against a plain scan.** A test compares how many records the index and a scan of every record find. It does not prove other queries.
- **The match score is a fixed formula.** When the full name and company match, it moves with email status, how recently the record was verified and duplicates. It is not a probability.

![The profile panel showing a match with its confidence and reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prospect-search-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[Express API]
  E[Browser extension] --> A
  A --> Q[Question to filter]
  Q -.optional.-> M[Model gateway]
  Q --> R[Rule parser]
  A --> I[(In-memory index)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript |
| Front end | React 18, bundled with esbuild |
| Server | Express on Node.js |
| Search | An in-memory inverted index |
| Model | A gateway set by `LLM_GATEWAY_URL` |
| Tests | Node's `node:test`, run with tsx |

## Run it

Needs Node.js 22 or newer.

```bash
cd projects/prospect-search-desk
npm ci
npm test
npm run build
npm start
```

Then open port 8080 on your machine, or the port you set in `PORT`.

## Technical details

- **Search:** words in the question's text field are looked up in an index over title, company and name. Other fields are tested record by record.
- **Data:** generated from a fixed seed when the server starts.
- **Privacy:** there is no sign-in. With a gateway set, your question and address are sent to it. The API allows calls from any web page.
- **Limits:** a question is cut to 200 characters and a JSON request body is limited to 8kb.
- **Extension:** it points at the live demo address, so a local server is not used unless you edit it.
- **Not included:** a database, real contact data, and sending email.
