# Which posts were real hits, and which did we pay for?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://earned-or-bought-post-sorter-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

Someone reporting on a brand's social media must say which posts worked. Views can be paid for, so a correct
number can carry a wrong sentence. This app sorts last week's posts into real hits, bought and normal,
and checks the note to the client.

**Live demo: [earned-or-bought-post-sorter-demo.tanglement.dev](https://earned-or-bought-post-sorter-demo.tanglement.dev)**

All data here is invented.

![Last week's posts sorted, each bar split into earned and bought views](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/earned-or-bought-post-sorter/docs/screenshot.png)

## Try it

1. Press **Sort last week's posts**. You read one sentence: the most watched TikTok video was mostly bought (1,080,000 of 1,294,650 views), and the strongest real hit is a LinkedIn post at 4.0 times normal.
2. Under **What makes a post a hit?** pick **Most views, as the network shows them**. The groups, sentence and note change. The count now says 11 bought posts were called a hit.
3. Pick **Views without an ad, against your normal** again and open **New flavour drop: maple oat bites**. A line shows each reading and the hour the ad began.
4. In the note, press **Use this correction**, type **Your name** and press **Release to the client**. You get the finished note to copy. Nothing is sent.

**Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Sentence | Read-aloud result, built by code from the rule you pick |
| Count | Errors on 96 older posts |
| Chart | Four groups, each network on its own scale |
| Evidence | Daily readings, the normal at that age, and the fields used |
| Note | Checked sentences, released by a named person |

The count, by `count.py`:

| Rule | Bought called a hit | Other posts called a hit | Real hits missed | Cannot tell |
|---|---|---|---|---|
| Most views | 11 | 0 | 6 | 12 |
| Earned against normal | 0 | 0 | 6 | 16 |
| Shares and saves | 2 | 6 | 26 | 9 |

We made these posts and set the answers by hand first. Nothing is claimed for real accounts.

## How the AI is kept honest

- **No model runs in the app.** A Claude model wrote the note drafts while the demo was built, one set per rule, from the prompts saved beside them.
- **Figures come from code.** Drafts hold placeholders such as `{w01.bought}`. A typed digit strikes the sentence.
- **Meaning is checked.** Praise may rest only on a post in the group "real hit". A total must say whether ads are in it. A stated reason for success is struck. The check is a word list, so it can miss a phrasing.
- **Release stays closed** while a struck sentence is unresolved. The server checks this too.

![The evidence of one post, with the hour the ad began](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/earned-or-bought-post-sorter/docs/detail.png)

## Who runs it this way

Fields follow the makers' pages: [Instagram media insights](https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/insights),
[Graph API insights](https://developers.facebook.com/docs/graph-api/reference/insights),
[TikTok Spark Ads](https://ads.tiktok.com/resources/help/article/spark-ads?lang=en),
[TikTok video plays](https://ads.tiktok.com/help/article/video-play?lang=en),
[TikTok video object](https://developers.tiktok.com/doc/tiktok-api-v2-video-object) and
[LinkedIn share statistics](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/organizations/share-statistics).
None of these pages opened from the build machine. Check the field names and wording there before relying on them.

Judging a post before its ad began, against its own network's normal, is our own method.

A real set-up would fetch these fields each morning and add one reading per post. This was not connected.

## Architecture

```mermaid
flowchart LR
  F[Invented files in the makers' shapes] --> L[load.py checks file and field]
  L --> S[sort.py with SQLite readings]
  S --> C[count.py against hand-set answers]
  S --> N[note.py checks recorded drafts]
  S --> A[app.py]
  C --> A
  N --> A
  A --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 standard library, one process |
| Data | JSON and CSV files, SQLite in memory |
| Page | One HTML file, plain JavaScript and SVG |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later.

```bash
PYTHONPATH=src python3 -m postsort.app   # http://localhost:8080
pip install -e ".[dev]" && ruff check src tests && pytest -q
```

## Technical details

- **Privacy:** no sign-in, no cookies, no stored input. The choice lives in your browser.
- **Limits:** request bodies up to 2,000 bytes; names up to 60 characters.
- **Data:** `tools/make_data.py` builds the files without reading the answers. A test flips them; the sorting stays.
- **Second brand:** another folder.
- **Assumptions:** a hit is twice the median of the last 30 earlier posts of that network and format, at the same age. Fewer than 10 means no normal yet. TikTok replays may add up to 15% to ad views.
- **Left out:** Threads, listening, forecasts, advice and dashboards: the job is one question.
- **Main choice:** judge before the ad began, which misses a post that takes off later. Not taken: subtracting ad views from lifetime totals.
- **At ten times the size:** keep readings in a database on disk and compute normals once a day, not on each request.
- **People's data and duties:** the files hold counts on a brand's own posts, no viewer data. Real use is bound by each network's developer terms, not read here.
