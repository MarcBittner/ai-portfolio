# Cleared model desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cleared-model-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that works with controlled data wants every team to use AI. The question for each
request is which model may see it. This app labels the request, searches only what the person
may read, picks the cheapest approved model that is strong enough or blocks the request, logs it,
and turns a month of use into advice for leadership.

All people, articles, models, prices and usage are made up. No model is called: answers are
quoted from the articles.

## Try it

Press **Take the tour**, or choose a person, type a question and press **Send through the desk**.

## What it does

| Part of the page | What it does |
|---|---|
| Ask | Labels the text public, internal, CUI or export-controlled CUI, then answers, or blocks and says why |
| Request log | Each request of this browser tab with label, model and cost |
| Report for leadership | Adoption, blocked share and cost by team; keep, cut or retire for each tool |
| Shared knowledge | Each article with its label, owner and review date, and whether the person may open it |

## Rules, and their limits

- **Articles are filtered before the search**, by group, CUI training and US person status. The limit: there is no sign-in; the person is chosen on the page.
- **The highest label wins**, of the question or of a quoted article.
- **Personal data is removed and a password or key stops the request.** The limit: patterns for US social security numbers, email addresses, US phone numbers and a few key shapes only.
- **Labels come from markings and a short word list.** Controlled data that carries neither passes as public or internal. This is a demonstration, not a compliance control.

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/cleared-model-desk
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8047
```
