# A node order that broke halfway

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://half-built-node-order-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NATS JetStream](https://img.shields.io/badge/NATS-JetStream-27AAE1?logo=natsdotio&logoColor=white)](https://docs.nats.io/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A customer orders a blockchain node (a computer that keeps a copy of the chain and answers apps).
The setup breaks halfway and the system tries again. Does the customer get one node, two, or none?
This page lets you break an order and count.

**Live demo: [half-built-node-order-demo.tanglement.dev](https://half-built-node-order-demo.tanglement.dev)**

Networks, prices and faults are made up. The nodes are small stand-in programs, not a real chain.

![An order without a key that ended as two nodes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/half-built-node-order/docs/screenshot.png)

## Try it

1. Leave **Where it breaks** on "Node starts, its answer is lost" and keep the key ticked. Press **Place the order**. After a few seconds you see **1 node**. The customer column says it is taking a little longer.
2. In the tour box, press **Switch the key off**, then **Place the order**. Now you see **2 nodes**, twice the monthly price, and one marked "Not on your account. Still billed."
3. Press **Break the disk step**, then **Place the order**. You get **1 node** even without the key, because the failed step made nothing.
4. Press **Show the 200 orders** to compare both ways, then **Close tour**.
5. **Reset sample data** deletes your orders and brings back the first view.

## What it does

| Part | What it does |
|---|---|
| Order | Network, size, where the setup breaks, and whether the order carries a key |
| Count | How many nodes are running at the end, which one is on your account, and the monthly cost |
| Setup steps | Reserve, disk, start, catch up, check, address, each with its failed tries |
| Two columns | What the customer read, and what happened behind it |
| 200 orders | Time until ready, orders that succeeded and nodes made twice, with and without the key |

## Who runs it this way

- [Temporal](https://docs.temporal.io/activity-definition) recommends that each step be safe to repeat, because a step can be retried after its work was done.
- The [idempotent consumer pattern](https://microservices.io/patterns/communication-style/idempotent-consumer.html) records which messages were handled, so a second delivery is skipped.
- [NATS JetStream](https://docs.nats.io/learn/jetstream/acknowledgment) delivers a message again when no acknowledgment comes.

## Why it is built this way

- **The key sits where the work is done.** The stand-in cloud remembers each key and returns what it already made. Without a key, a second start request makes a second process.
- **Handled notes are not enough alone.** A worker saves "this step is done" with the result, in one database transaction. A lost answer leaves nothing to save, so only the key prevents the double. A test shows this.
- **Workers can die.** Tests kill a real worker at each step: before the work, before saving and after saving. The queue delivers the step again, and the order finishes with one node.
- **Giving up cleans up.** After three failed tries the order stops. With the key, the cloud can find and remove everything made for it. Without it, nodes can stay running unknown.
- **The numbers are counted.** `python -m nodeorder.record` runs the same 200 orders both ways and writes the table.

![The steps, the customer's messages and the log of one order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/half-built-node-order/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> W[FastAPI]
  W -->|publish first step| Q[NATS JetStream]
  Q --> K[2 worker processes]
  K -->|next step| Q
  K -->|request, with or without key| C[Stand-in cloud]
  C --> N[Stand-in node processes]
  W --> S[(SQLite: orders and handled steps)]
  K --> S
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Queue | NATS server with JetStream, through nats-py |
| State | SQLite |
| Tests | pytest with a real queue and real processes, ruff |
| Container | Docker, one container |

## Run it

Needs Python 3.11. The queue server comes with the install.

```bash
cd projects/half-built-node-order
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m nodeorder
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in and no typed text. Each page sees only the orders it placed. Orders older than ten minutes are deleted when the next one arrives.
- **Limits:** six orders at once and 24 stand-in nodes. Each node stops after three minutes. A restart empties everything.
- **Data:** step lengths and prices are made up, so seconds only compare the two ways.
- **Tests:** the lost answer, clean failures, giving up, repeated delivery and killed workers. Killing the queue or the stand-in cloud is not tested.
- **Assumptions:** the provider can accept a key with a request. If it cannot, you must search for what exists before retrying.
- **Left out:** wallets, coin prices, a fleet dashboard, sign-in and any language model.
- **Main choice:** a small queue with saved steps, so each safety step is visible. The option not taken was a workflow engine such as Temporal.
- **At ten times the size:** state moves to a shared database, the queue runs as a cluster, and workers scale by queue length.
- **People's data:** the app stores order choices only, on the server running it. It keeps no names, addresses or request log.
