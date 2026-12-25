# Chinese policy notices, collected, summarised and searchable

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://policy-corpus-ingest-api.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

People who follow Chinese government policy get notices from several places, in several
layouts. This app collects them into one list, skips repeats, adds an English summary and
lets you search them and ask questions about them.

**Live demo: [policy-corpus-ingest-api.demo.tanglement.ai](https://policy-corpus-ingest-api.demo.tanglement.ai)**

The notices, numbers and figures are invented. Nothing is crawled.

![Notices enriched in English with the checks on each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/policy-corpus-ingest-api/docs/main.webp)

## Try it

1. Press **Ingest all three**. A web page, a text notice board and a news feed are read into one record shape. A repeated notice is reported and skipped.
2. Press **Enrich all notices** and wait, which can take a few minutes. Each notice shows its summary, topic, who wrote them, and any checks.
3. Press **semiconductor subsidy**, then **稀土**. English words are expanded into Chinese terms, and Chinese matches the original text.
4. Press **EV export rules?**. You get an answer with numbered sources.
5. Press **Show main.tf** to read a cloud layout for the same pipeline. It is not applied.

## What it does

| Part of the page | What it does |
|---|---|
| Collect and parse | Reads three layouts and drops repeats |
| Enrich | Code pulls out facts, a model writes the summary and picks a topic |
| Search | Full text search in English and Chinese |
| Ask, with citations | A short answer with numbered sources |
| AWS layout | A Terraform file: storage, queue, database and compute cluster |

## How the AI is kept honest

- **Code extracts the facts.** Issuer, document number, amounts and dates come from the feed and from patterns. The limit: an amount form the patterns do not cover is missed or misread, and an unknown issuer gets no English name.
- **A model summary is checked.** Code checks for 3 to 40 words, for digit figures found in the notice, and for scaled amounts such as "billion" within one percent. The limit: commas split figures, and number words and meaning are not checked.
- **The topic is checked against keywords.** It must be on a fixed list and agree with the keyword rule when the rule finds one. The limit: the keyword rule can itself be wrong.
- **An answer needs a citation.** With no tag such as [1], or such a tag outside the retrieved list, the top notice's stored summary is shown. The limit: other tag forms are ignored, and support is not checked.
- **Repeats are matched on text.** Width and spacing differences are ignored. The limit: a reworded notice is stored again.

![A search in English expanded into Chinese terms](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/policy-corpus-ingest-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Three bundled feeds] --> P[Parsers] --> H[Repeat check] --> D[(SQLite with a text index)]
  D --> E[Enrich] --> M[Chat completions endpoint]
  M --> C[Checks] --> D
  D --> S[Search] --> A[Ask] --> M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, Django, gunicorn |
| Page | One static HTML file with its script inline |
| Data | SQLite with its FTS5 text index |
| AI | Optional. A chat completions endpoint that needs no key or model name, set in `LLM_GATEWAY_URL` |
| Tests | pytest, with ruff for lint |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
gunicorn --bind=127.0.0.1:8080 policyflow.wsgi
```

Then open port 8080 on your machine.

## Technical details

- **Without a model:** facts, topic and summary come from rules, and answers show the top notice's stored summary, which is empty before enriching. The page says so.
- **Privacy:** there is no sign-in. Loading the page clears the shared collection, so one visitor can clear another's.
- **With a model:** the notice text, or the question with the matching summaries, goes to the endpoint with a visitor address.
- **Cloud layout:** storage with versioning, a queue with a dead-letter queue, an encrypted Postgres database and a container cluster. It is a reference.
- **Limits:** the feeds are bundled and the glossary is short. Chinese is searched as unbroken phrases, so a whole question in Chinese often finds nothing. Some broken model replies end in a server error.
- **Tests:** they cover the three parsers, repeats, search, citations, some checks and some web routes.
