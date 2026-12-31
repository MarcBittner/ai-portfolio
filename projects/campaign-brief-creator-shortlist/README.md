# Which ten creators should we ask?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://campaign-brief-creator-shortlist.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)
[![bge-small-en-v1.5](https://img.shields.io/badge/model-bge--small--en--v1.5-6b7280)](https://huggingface.co/BAAI/bge-small-en-v1.5)

A brand team has a campaign brief and must pick whom to approach among hundreds of creators
(people paid to post about products). This page turns the brief into conditions you can correct,
then lists ten creators, each with the reason and the post that shows the fit.

**Live demo: [campaign-brief-creator-shortlist.demo.tanglement.ai](https://campaign-brief-creator-shortlist.demo.tanglement.ai)**

All 400 creators, their posts, fees and audiences are made up.

![The conditions read from a brief and the first creators with reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-brief-creator-shortlist/docs/screenshot.png)

## Try it

1. Keep **Trail running shoe** and press **Find ten creators**. **What the page understood** shows United States, 40, Running, 2500 and running shoes. 15 of 400 creators pass, and ten are listed.
2. Scroll to **Biggest name left out**. @saffron.wagon has 874,400 followers, but the fee is $9,150 and only 3% of followers are in the United States.
3. Change **Most we pay for one post ($)** to 9000 and click elsewhere. **What your change did** shows three who came in, with their old fee problem, and three who went out, with their new place.
4. Choose **Budgeting app for students** under **Sample brief** and press **Find ten creators**. **gambling** is ticked, and 24 creators pass.
5. Press **Reset sample data** to return to the first visit.

## What it does

| Part | What it does |
|---|---|
| Campaign brief | Three editable samples, up to 1,500 characters |
| What the page understood | Conditions you can correct, such as country, topic, fee limit and exclusions |
| Ten to ask | Ranked creators with the reason, its figures and the closest post |
| What your change did | Who came in, who went out, and why |
| Biggest name left out | The most followed creator on the topic that a condition removed |
| How the order is made | The method, the test result and the database query |

## How the AI is kept honest

- **Meaning never overrides a condition.** SQL removes creators first. A test compares that query with a second reading of each condition.
- **No model writes a number.** Code builds each reason from the database.
- **A model reading of a brief is checked.** Fees and percentages must come from the brief. A failed answer is replaced by plain rules, and the page says why.
- **The page says who read the brief.** The three unchanged samples use recorded answers of a Claude model. Changed text goes to plain rules, or to a live model when one is configured.
- **The ranking is tested, and it is not perfect.** 30 briefs had their fitting creators listed, and committed, before any ranking code. On average 4.7 of the ten fit, against 2.8 when sorted by followers, where at most 5.6 could. A plain word match scores 4.2. Afterwards the post wording for three subjects was widened, and this model was picked over all-MiniLM-L6-v2 (4.3) by these same 30 briefs, so read 4.7 as a little kind. The lists themselves did not change.

![Who came in and who went out after raising the fee limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-brief-creator-shortlist/docs/detail.png)

## Who runs it this way

Filtering first and then ranking by meaning is documented for BigQuery: a `WHERE` inside the table
given to `VECTOR_SEARCH` filters before the search (with a vector index, only on its stored or partitioning columns;
the query below skips the index and compares every row).
Source: [BigQuery vector indexes, pre-filters and post-filters](https://docs.cloud.google.com/bigquery/docs/vector-index).
This page runs on a small local SQLite file. A warehouse version could look like this, written from the
[function reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/search_functions) and not run.

```sql
WITH hits AS (
  SELECT base.creator_id, 1 - distance AS score
  FROM VECTOR_SEARCH(
    (SELECT creator_id, embedding FROM shortlist.creator_posts
     WHERE topic = 'Running' AND us_share >= 40 AND fee <= 2500
       AND NOT paid_for_running_shoes_6m),
    'embedding',
    query_value => @brief_vector,
    top_k => 1000,
    distance_type => 'COSINE',
    options => '{"use_brute_force":true}')
)
SELECT creator_id, AVG(score) AS score
FROM (SELECT * FROM hits WHERE TRUE
      QUALIFY ROW_NUMBER() OVER (PARTITION BY creator_id ORDER BY score DESC) <= 3)
GROUP BY creator_id
ORDER BY score DESC
LIMIT 10;
```

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> R[reader.py: brief to conditions]
  R -. optional .-> G[Model gateway]
  R --> S[search.py: SQL filter, then rank]
  S --> M[bge-small-en-v1.5 on CPU]
  S --> D[(SQLite, post vectors)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | SQLite, read only at run time |
| Meaning | bge-small-en-v1.5 with ONNX Runtime, tokenizers and NumPy |
| Tests | pytest and ruff, in Docker for hosting |

## Run it

Needs Python 3.11 and an internet connection for the first download of the model.

```bash
cd projects/campaign-brief-creator-shortlist
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m shortlist.fetch_model ~/.cache/shortlist-model
ruff check src tests && pytest -q
python -m shortlist
```

Then open http://localhost:8080. Or run `docker build -t shortlist . && docker run -p 8080:8080 shortlist`.

## Technical details

- **Privacy:** briefs are not stored. With a gateway set, a changed brief is sent to it.
- **Limits:** 1,500 characters per brief. The search sentence cannot express "not".
- **Data:** creators come from a fixed seed. Subjects to avoid are tagged, not detected.
- **Tests:** filter, figures, changes, model check, word fallback, bad input.
- **Assumption:** one flat fee per post, a total budget split over ten.
- **Left out:** chat, real creators, pictures of people, contracts, payment.
- **Main choice:** the model runs in the container, not at a hosted service, so no key is needed.
- **At ten times the size:** a warehouse with a vector index.
- **Real data:** none here. Real creator profiles are personal data, and [GDPR Article 14](https://publications.europa.eu/resource/celex/32016R0679) requires telling people when their data was collected elsewhere.
