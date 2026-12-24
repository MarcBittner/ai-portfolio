# Cost and database review for one platform change

[![Live demo: none](https://img.shields.io/badge/live_demo-none-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/club-platform-change-review#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![Symfony](https://img.shields.io/badge/Symfony-000000?logo=symfony&logoColor=white)](https://symfony.com/)

A golf club booking platform plans a change, such as opening all tee times at 7:00 am. Someone
has to say what it does to the monthly cloud bill and whether the database will cope. This page
estimates the bill, reviews the SQL behind the change, and writes the decision down.

**Live demo: [none, run it on your own machine](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/club-platform-change-review#run-it)**

The platform, its traffic and its tables are invented. Prices are approximate list prices, not a quote.

![Change review page with the monthly cost before and after](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/club-platform-change-review/docs/main.webp)

## Try it

Start it as shown under [Run it](#run-it) and open http://localhost:8080.

1. The change "Tee-time release at 7:00 am" is already selected. Press **Estimate cost**. The table compares today with the change, and ends with a delta of +$2,788.22 per month.
2. Tick **add a Redis read-through cache** and **1-year compute savings plan**, then press **Estimate cost** again. The delta falls to +$497.12. With the cache the database needs a class two sizes smaller, which saves more than the cache costs. The savings plan takes off another $314.26.
3. Under **2. Review the SQL the change leans on**, press **Review query**. The verdict is **change before launch**. It names the missing index and prints an `ALTER TABLE` line for it.
4. Pick **Front-desk member search by name** and press **Review query**. It flags a leading wildcard and a deep `OFFSET`.
5. Press **Write the ADR for this change**. The record holds the context, decision, database findings and cost.

## What it does

| Part | What it does |
|---|---|
| Pick the change | Three planned changes, with a cache and a savings plan as options |
| Monthly total | Today and after the change, line by line |
| Review query | Findings by severity, a verdict and an index suggestion |
| Architecture decision record | A markdown text to hand to the engineering team |

## Why it is built this way

- **The bill is arithmetic you can check.** Each line is a quantity times a price from one table in `Pricing.php`. No language model is involved. The prices are typed in and approximate, so they go stale when the cloud provider changes them.
- **The database size follows the load.** Peak requests times queries per request, less what the cache takes, picks the smallest class that fits. The cache is assumed to take 80%. Above the largest class in the table, the page still picks that class and gives no warning.
- **Index advice follows one order.** Columns compared with `=` come first, then one range column, then the sort column. This holds for one table with conditions joined by AND. It reads a `BETWEEN` range but misses most ranges written with > or <. Queries with OR or a JOIN are not understood and can come back as **acceptable**.
- **The decision record names what blocks the change.** It counts the queries that must change before launch and prints the suggested index for each. It reviews the four sample queries, not the text you typed.

![Query review with the missing index and the suggested statement](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/club-platform-change-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] -->|/api/estimate| C[CostEstimator]
  P -->|/api/query-review| Q[QueryReviewer]
  P -->|/api/adr| W[AdrWriter]
  S[Scenarios] --> C
  T[Pricing] --> C
  D[Schema: tables and sample queries] --> Q
  C --> W
  Q --> W
```

`App.php` maps the routes to these classes. Each request is worked out from scratch, and nothing is stored.

## Stack

| Layer | Choice |
|---|---|
| Server | PHP with the Symfony HttpFoundation and Routing components |
| Screen | One page, served from `Page.php` |
| Database | None. The review reads SQL text against a fixed table list |
| Tests | PHPUnit |

## Run it

Needs Docker. Run from this folder.

```sh
docker build -t club-review .
docker run -p 8080:8080 club-review
```

The tests:

```sh
docker run --rm -v "$PWD:/app" composer:2 install --ignore-platform-reqs
docker run --rm -v "$PWD:/app" -w /app php:8.3-cli vendor/bin/phpunit
```

## Technical details

- **Privacy:** no accounts, no stored input, and no calls to outside services.
- **Limits:** SQL of up to 2000 characters, `SELECT` only, on four known tables. Other statements and unknown tables get an error message. Nothing is run on a real MySQL.
- **Cost model:** one application task per 40 requests per second plus a spare. A savings plan takes 30% off tasks and database. The second region is priced as a full copy of the first.
- **Data:** three changes in `Scenarios.php`, tables and sample queries in `Schema.php`.
- **Tests:** 12 tests cover the estimate, the query review and the routes.
- **Not included:** live prices, `EXPLAIN`, a real cloud account, sign-in.
