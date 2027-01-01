# Lost message, two trackers: find the difference and repair it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lost-message-sync-repair.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A team keeps an old ticket system beside a new work tracker. A small program copies changes between them.
When a message goes missing or arrives wrong, this app shows what that program does, and why.

**Live demo: [lost-message-sync-repair.demo.tanglement.ai](https://lost-message-sync-repair.demo.tanglement.ai)**

Both systems and all 30 jobs are invented.

![One job side by side after a lost message, with the comparison result and the log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lost-message-sync-repair/docs/screenshot.png)

## Try it

1. Keep the first **Job**, **In the new tracker, change** priority **to** urgent, and **The message gets lost**. Press **Make the change**. The heading says the two sides are not the same, and the log is empty.
2. Press **Compare both sides**. It finds 1 differing pair out of 30 and repairs it. The log shows the write and the reason.
3. Press **Reset sample data**. Choose **The old system changed the same field too** and press **Make the change**. The connector writes nothing and asks you to decide.
4. Press **Keep high (old system)**. The value is written to the new tracker, and both sides match.
5. Reset again, choose **The message arrives twice** and make the change. The second copy does nothing.

The **Show me in 4 steps** link resets the sample data and walks through steps 1 and 2.

## What it does

| Part | What it does |
|---|---|
| Change form | Changes one field of one job in the new tracker, and picks the mishap |
| Side by side | The same job read from both systems now, with the old system's own wording |
| Compare both sides | Reads both full lists and repairs differences without any message |
| Your call | Both values and two buttons, when both sides changed one field |
| Log | For each step: what arrived, what was done, why, and by whom |

## Why it is built this way

- **Nothing is trusted before its signature.** An HMAC is computed over the exact bytes received and compared in constant time. A wrong one gets 401.
- **A repeat does its work once.** Handled event ids are stored under a primary key. They are recorded only after the writes succeed.
- **Old news and our own echo change nothing.** A message no newer than what was already read is ignored. A message caused by the connector's own write is never sent on.
- **Merging is three-way.** Each field is checked against the value both sides last agreed on. One side changed: copy it. Different fields: keep both. Same field: a person decides. A decision on outdated values is refused.
- **Messages are not the only path.** Compare reads both APIs page by page, so a message that never came is still found.

![A held conflict with both values and the two buttons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lost-message-sync-repair/docs/detail.png)

## Who runs it this way

The new tracker follows the published interface of an open work tracker. Its [webhook page](https://developers.plane.so/dev-tools/intro-webhooks) and
[API reference](https://developers.plane.so/api-reference/introduction) were opened on 31 December 2026.

- **Copied:** the `X-Plane-Signature`, `X-Plane-Delivery` and `X-Plane-Event` headers; HMAC-SHA256 over the raw body; the v2 payload; a stable `event_id` with a new `delivery_id` per attempt; `workitem.updated`; the [v2 work item paths](https://developers.plane.so/api-reference/v2/work-items/list-work-items) to list, read and patch; `X-Api-Key`; [offset pages](https://developers.plane.so/api-reference/v2/pagination); `external_id` and `external_source`.
- **Why loss is real:** the webhook page says 4xx answers are not retried, and events during a disabled webhook are not queued.
- **Not copied:** rate limits, retry timing, other events and fields, cursor pages. Unset values are sent as null, while the page's examples show the text "None". The same page names events `workitem.updated` in its table but not in one example; the table is followed.
- **A catch for closed sites:** the page says webhook addresses must be publicly reachable and local ones are refused. Here both run on one machine. A closed site must solve that or rely on comparing.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> D[Django connector]
  D --> Q[(SQLite in memory)]
  D -->|read and write| T[Stand-in tracker]
  D -->|read and write| O[Stand-in old system]
  T -->|signed messages| N[Faulty network, on request]
  O -->|signed messages| N
  N -->|webhook| D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, Django 5, Waitress |
| State | SQLite in memory |
| Stand-ins | Two WSGI apps on their own loopback ports |
| Page | Plain HTML, CSS and JavaScript, nothing loaded from outside |
| Tests | pytest over real HTTP, ruff |

## Run it

Needs Python 3.11. Then open http://localhost:8080.

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m syncdesk
```

Or `docker build -t sync . && docker run -p 8080:8080 sync`.

## Technical details

- **Privacy:** no sign-in. Each browser tab gets a random visit id and its own copy of both systems.
- **Limits:** titles up to 80 characters. Up to 200 visits are held; the oldest is dropped. A restart forgets everything.
- **Not protected:** no lock between reading a system and writing to it, so an edit in that moment can be overwritten.
- **Data:** 30 invented jobs, built in code.
- **Tests:** each fault, forged signatures, a side that is down, visitor isolation, and no outside connections.
- **Assumptions:** `external_id` holds the old ticket number; states are mapped by a fixed table; the old system can send signed notices, by a scheme invented here.
- **Left out:** sign-in, language model, board, new or deleted items, comments, assignees, retry queue.
- **Main choice:** on a message, read both sides and merge. Not taken: apply the message contents, where the last writer wins.
- **At ten times the size:** Postgres for connector state, a queue between receiving and working, comparing only recently changed items, and respect for rate limits.
- **People's data:** this demo holds none about real people. A real connector copies staff names and free text; for people in the EU the [GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj) applies.
