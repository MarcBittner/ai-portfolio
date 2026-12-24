# AI Search Visibility Audit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-search-visibility-audit-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

People now ask AI search tools what to buy, and a shop's site is often left out of the answer.
This app takes the questions customers ask, checks whether AI crawlers can read an answer on the
site, and says what to fix first.

**Live demo: [ai-search-visibility-audit-demo.tanglement.dev](https://ai-search-visibility-audit-demo.tanglement.dev)**

The shop, its pages and the citations are invented.

![Questions with the next step for each, under three summary tiles](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-search-visibility-audit/docs/main.webp)

## Try it

1. Read the three tiles. 2 of 14 questions can be answered from the site, 9 are lost to a crawler rule or to JavaScript, and 8 of 56 citations are the shop's.
2. Press **Write brief** beside "does my tap water have lead". The brief names the blocked bot, `PerplexityBot`, and the rule that blocks it, `Disallow: /guides/`.
3. In the **robots.txt** box, replace the text with two lines: `User-agent: *` and `Disallow: /cart`. Tick **Pretend all page text is sent in the server HTML** and press **Run audit**. The first tile goes to 11 of 14 and the second to 0. The third stays at 8 of 56.
4. Under **Structured data**, choose the page `/products/under-sink-filter` and press **Validate JSON-LD**. It is not valid JSON, because of a stray comma. Add a USD price currency after that comma and check again. It passes.

## What it does

| Part of the screen | What it does |
|---|---|
| Questions customers ask | 14 questions with the page that fits, who is cited, and one next step |
| Brief | A task list for the developer and the writer, ready to copy |
| AI crawler access | Which of five bots may read each page, and how many words arrive without JavaScript |
| Structured data | Checks the JSON-LD block of a page and names the missing field |
| Who the engines cite | Each source's share of the citations |

## Why it is built this way

- **Each question gets one next step.** A blocked page comes first, then text that needs JavaScript, a missing page, thin text, and too few citations. Limit: a page counts as a match when it holds more than half of the question's key words. A page that says the same in other words is missed.
- **Crawler rules are read by the published standard.** A group that names the bot replaces the general one, the longest rule wins, and a tie is allowed. Limit: a bot name must match in full, and encoded characters in a path are compared as typed.
- **Blocking the training bot does not count against you.** `GPTBot` collects training data, so the tiles ignore it. Limit: that split is fixed in the code, and is only right while the bots keep these jobs.
- **Fixing access changes what can be read, not who is cited.** Limit: the citations are a fixed sample. The app asks no search tool, so it cannot show that a fix worked.

![The audit after the crawler rules are fixed: more answers readable, same citations](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-search-visibility-audit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> A[Audit]
  A --> R[robots.txt parser]
  A --> J[JSON-LD check]
  D[Sample pages, questions, citations] --> A
  A --> W[Brief]
```

## Stack

| Layer | Choice |
|---|---|
| Language | JavaScript on Node 22, with no packages to install |
| Server | `node:http` |
| Page | HTML, CSS and one script |
| Data | A sample site in `src/data.js` |
| Tests | The test runner built into Node |

## Run it

Needs Node 18 or later. There is nothing to install.

```bash
cd projects/ai-search-visibility-audit
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** the server stores nothing. The text you paste is checked and sent back, and a request over 20,000 characters is refused.
- **JSON-LD check:** it knows the required fields of six types, such as `Product` and `HowTo`. Other types pass if the block is valid JSON with the right context and a type.
- **Brief:** it is put together from the audit by code. No language model is used. For a page that does not exist yet, it still says "which the page does not say yet".
- **Limits:** the word match and the crawler rules run on the sample site. You can change the robots.txt text and the JSON-LD, not the pages.
- **Tests:** 9 tests cover the rule parser, the JSON-LD check, the next step for each question, the brief and the server.
- **Not included:** reading a real website, asking real search tools, and history over time.
