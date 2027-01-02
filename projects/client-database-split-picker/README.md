# Which client should get its own database first?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-database-split-picker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A software manager whose eight clients share one database has to propose which one to move out first.
This app prices every way to split them. The obvious move, the largest client, can make the bill higher.

**Live demo: [client-database-split-picker.demo.tanglement.ai](https://client-database-split-picker.demo.tanglement.ai)**

The shift-booking service, its clients, loads and bills are invented. The unit prices are real public prices.

![Today's bill and eight clients, each with its share and what really leaves the bill](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-database-split-picker/docs/screenshot.png)

## Try it

The page's **Show me in 4 steps** walks the same path. By hand:

1. Press **Find the cheapest split**. You read "Move Lakeside. The bill falls from $18,322 to $13,974 a month." and that moving Northfield, the largest client, would raise it to $22,221.
2. Tap **Northfield**. The bill rises to $17,449, and one sentence says the shared database still needs the same size, so nothing is saved on its servers.
3. Press **Back to the cheapest split**, then **Download the one-page proposal**: the new bill line by line, the one-time sum and five steps, each with a way back.
4. Press **See a platform where the answer is: nobody**, read "Move nobody. All 255 other splits cost more.", then press **Back to the first set of clients**.

## What it does

| Part | What it does |
|---|---|
| Measured use | Reads hourly snapshots shaped like PostgreSQL statement counters, plus the server's processor load |
| Pricing | Tries all 256 splits, four ways to run each database |
| Client rows | The share of today's bill beside what really leaves it |
| Trials | Load, reads and writes 20 percent lower and higher. Lakeside stays first in 7 of 9 |
| Proposal | One printable page with five steps |

## Why it is built this way

- **Servers come in steps.** Each size is twice the one before. The size follows the busiest hour of the clients that share it, added up hour by hour, and the data in daily use. Clients busy at different hours share well.
- **The storage plan belongs to a whole database.** One client with heavy nightly reads can push everyone into the dearer plan. Alone, it gets its own.
- **Deleting rows does not shrink the storage bill.** So the plan says to drop the client's partition, and the saving counts from that step.
- **The first month is dearer.** Both databases run side by side. A split that does not earn that back within twelve months is not proposed.
- **No language model.** The sums are ordinary code, checked against a second, plainly written calculation for all 256 splits.

![Moving the largest client raises the bill](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-database-split-picker/docs/detail.png)

## Who runs it this way

Amazon's guide for software sold to many clients, the SaaS Lens, describes mixing shared and separate resources as normal, and says to measure each client's use of a shared resource first: [silo, pool and bridge models](https://docs.aws.amazon.com/wellarchitected/latest/saas-lens/silo-pool-and-bridge-models.html), [expenditure awareness](https://docs.aws.amazon.com/wellarchitected/latest/saas-lens/expenditure-awareness.html). Both pages were read on January 1, 2027.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[server.py]
  S --> A[answer.py]
  A --> P[plan.py: limits, four ways, 256 splits]
  P --> U[usage.py: hourly use]
  U --> F[(snapshot and server files)]
  P --> J[(prices.json, rules.json)]
  S --> R[proposal.py]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript and inline SVG curves |
| Server | Python 3.11 standard library |
| Data | CSV and JSON files written by `generate.py` |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/client-database-split-picker
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m splitpicker
```

Open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, cookies or personal data. The server stores nothing a visitor sends.
- **Limits:** two servers per database; busiest hour under 60 percent of the processors; data in daily use within 75 percent of memory. The percentages are this made-up firm's rules.
- **Data:** an invented December 2026, with a counter reset, a missing hour and a nightly job that belongs to nobody.
- **Prices:** Aurora PostgreSQL, US East, from the [price file](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonRDS/current/us-east-1/index.csv) published 2026-12-18. The prices in the table and the AWS and PostgreSQL pages linked in the app were checked on January 1, 2027.
- **Tests:** bills worked out by hand, limits at their edges, the reader against written answers, all 256 splits twice, real requests.
- **Wider check:** on 200 platforms we made up, moving the largest client lowered the bill in 64, the best answer was nobody in 103, and a database for every client was the dearest of three choices in 166. It does not show how often the rule fails in real firms.
- **Assumptions:** 4 serverless capacity units count as 1 processor; each further database costs $250 a month; large tables are partitioned by client.
- **Left out:** backups, traffic, tax and multi-year contracts, which can change the answer. No AWS account is connected.
- **Main choice:** price every split, not "largest first".
- **At ten times the size:** too many splits to list; a search would not prove the cheapest.
- **People's data:** none is held. A real version would leave statement text behind, and legal duties would move with each database.
