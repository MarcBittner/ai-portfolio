# Test whether a joined customer profile is safe for a support agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://unified-profile-agent-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company holds several records for one customer, and a support agent needs them joined. Join too little and orders go missing. Join too much and one person's order is read to another. This app lets you change the matching rules and see which test calls break.

**Live demo: [unified-profile-agent-bench.demo.tanglement.ai](https://unified-profile-agent-bench.demo.tanglement.ai)**

All the data is invented.

![The bench with match scores and test results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/unified-profile-agent-bench/docs/main.webp)

## Try it

1. Under **Identity resolution rules**, leave the two ticked rules as they are and press **Run agent tests**. You see 8 of 8 passed.
2. Tick **Phone number alone**. T4 fails: two people share a phone, and the agent reads out an order where it should have handed the call to a person.
3. Untick it and tick **Email address alone**. T5 fails: a shared family email makes the agent tell Ruth about another person's camp stove.
4. Untick it and tick **Fuzzy last name, first name and postal code**. All calls pass and match recall rises from 88% to 100%.
5. Under **Try a call**, set **Customer says** to "Is a sticking zipper covered by warranty?" and press **Ask agent**. The reply names the article it came from, and the lines below show the agent's steps.

## What it does

- **Identity resolution rules**: six match rules you can tick, with precision, recall and a count of profiles that mix two people.
- **Agent test calls**: eight scripted calls with an expected answer or handoff.
- **Try a call**: your own phone number and question.
- **Unified individuals**: the joined profiles with lifetime value, open cases and a segment.

## How the AI is kept honest

- **Match rules are judged by what the agent does.** The test calls check whose records each answer used, because a bad merge tells a customer about someone else. Limit: the eight calls are fixed and cover only the sample data.
- **An unclear caller goes to a person.** When the words pick the order or case topic, a number that matches no profile, or more than one, is handed off. Limit: a wrong merge looks like one clear match, and other wording such as "Is my repair done?" goes to article search with no caller check.
- **Policy answers come from an article.** A search picks a paragraph and quotes it, and a low score hands the call off. Limit: a shared word can pull in a paragraph that does not answer the question.
- **A model may only reword.** The rewording is dropped if its digits or listed number words differ from the checked answer's set. Limit: a changed status, name or meaning passes.

![A failed test call](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/unified-profile-agent-bench/docs/after.webp)

With no gateway set, the fixed reply is used and the page says so. Lifetime value and open cases are SQL over the joined records, so they change with the rules.

## Architecture

```mermaid
flowchart LR
  Src[Records from four streams] --> Match[Match rules]
  Match --> Prof[Unified profiles]
  Prof --> SQL[SQLite insight and segment]
  SQL --> Table[Profiles table]
  Q[Caller and question] --> Agent[Topic agent]
  Prof --> Agent
  Agent --> Search[Article search]
  Agent --> Model[Optional rewording]
  Model --> Check[Number check]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Web server | FastAPI with Uvicorn |
| Input shapes | Pydantic |
| Query store | SQLite, in memory |
| Article search | BM25 written in `retriever.py` |
| Page | HTML, CSS and script |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |

## Run it

You need Python 3.11 or later. No model is needed.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn profilebench.api:app --port 8080
```

Then open the local address on port 8080.

## Technical details

**Privacy.** The people and records are made up. With a gateway set, the finished reply and your network address are sent to it, not your question.

**Limits.** Topics are chosen by keywords, so "Where can I return my boots?" is treated as an order question. Nothing you tick is saved. The server builds the database anew for each request.

**Data.** 13 source records from four streams, nine orders, four cases and four articles, all in `data.py`.

**Tests.** `pytest -q` covers normalisation, the merge failures above, the SQL totals and the API.

**Words.** Data streams, unified individual, calculated insight, segment, topics and actions follow Salesforce data platform and Agentforce naming. This runs on neither product.

**Not included.** No sign-in, vector search or real connectors.
