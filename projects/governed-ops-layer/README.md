# One operating record

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://governed-ops-layer.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A commercial repair company keeps customers in a CRM, money in accounting and work in a service
desk. This joins the three into one record per customer, finds the work that falls between them
(finished jobs never invoiced, reminders about to chase an unhappy customer, addresses that differ)
and writes nothing until a person with the right role approves.

**Live demo: [governed-ops-layer.demo.tanglement.ai](https://governed-ops-layer.demo.tanglement.ai)**

All names and figures are made up. The three systems are stand-ins inside the demo and nothing is
sent. Message drafts come from fixed rules, not a language model. The role is chosen on the page:
there is no sign-in.

## How it works

- Records are matched by email domain, then by name. What matches nothing waits for a person to link.
- Actions over $5,000 need the finance manager; the server refuses anyone else.
- Each action writes once. A webhook event id seen before changes nothing.
- Every step, accepted or refused, goes into a hash-chained log.
- The server keeps nothing: the page sends its own list of steps and the state is rebuilt.

## Stack

Python, FastAPI, SQL (SQLite in memory) and React.

## Run it

```
pip install -e '.[dev]'
pytest -q
uvicorn opslayer.api:app --port 8080
```
