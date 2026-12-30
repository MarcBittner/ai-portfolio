# Recommender cutover desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://reading-recs-cutover-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A reading app wants to replace a collaborative-filtering recommender that cannot serve new readers,
without breaking what readers get today. The new recommender runs beside the old one, and each
reader group gets traffic only while its checks pass.

**Live demo: [reading-recs-cutover-demo.tanglement.dev](https://reading-recs-cutover-demo.tanglement.dev)**

The books and readers are made up. The data is built so that friends and today's reading matter, so
the figures show how the desk decides, not how real readers behave.

## Try it

Press **Guided tour**, or:

1. Under **2**, move a passing group to 5%, 25%, 100%.
2. Under **1**, break serving. Failing groups go back to the old recommender.
3. Under **3**, pick a reader and compare the two lists.
4. Under **4**, read an A/B test.

## How it works

- Old: item-to-item collaborative filtering on past reading.
- New, stage one: candidates from co-reading, favourite genres, friends' shelves, the book club and popular books.
- New, stage two: a logistic ranker trained on half of the readers and scored on the other half.
- Gates per group: recall@10 at least one point above the old, a list for every reader, serving features within 50% of their training means, the whole catalogue indexed, p95 scoring time under 50 ms.
- The A/B reading is a two-proportion normal interval with the sample size for 80% power.

It keeps no data on the server: switches and traffic shares live in the open page.

## Run it

`./run.sh setup && ./run.sh serve`
