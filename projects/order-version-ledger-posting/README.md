# Order messages that arrive twice or late, posted once to the accounts

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://order-version-ledger.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A sales system sends each order as a message, and may send it again or send an old version after a new one.
This app works out what belongs in the ledger (the accounting books), what waits, and whether the totals add up.

**Live demo: [order-version-ledger.demo.tanglement.ai](https://order-version-ledger.demo.tanglement.ai)**

The company, orders and amounts are made up. Infor is not connected. The finance system here is a small stand-in.

![Twelve messages with their verdicts and the totals of both sides](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-version-ledger-posting/docs/screenshot.png)

## Try it

1. Press **Post the messages**. You see 7 posted and 2 waiting. The ledger is short by 480.00, 120 bottles and 1 order.
2. Press the first row, order SO-1007. It names the field and value that stopped it, and the answer written for the sender.
3. In **One case of hand soap is**, choose **24 bottles** and press **Approve the rule and post**. The money adds up, but 120 bottles too many left stock.
4. Choose **12 bottles** and press the same button. All three rows add up.

## What it does

| Part | What it does |
|---|---|
| Reading | Checks each XML message against its headers. Refuses a DOCTYPE and files over 200 KB |
| Versions | Takes a higher version, ignores a lower one or a repeat, holds the same version with other content |
| Posting | Posts only what is newly shipped. An order that is only entered posts nothing |
| Waiting | A missing rule, customer or item undoes the whole message and writes a ConfirmBOD with the reason |
| Totals | Compares amount, units and orders with the sales report and the warehouse count |
| One message | `POST /api/messages?rule=12` takes one XML file and answers with its verdict |

## Why it is built this way

- **A message number is not enough.** A repeat can carry a new one. The key is tenant, accounting entity, location, document type, document number and revision, and the version is compared as a number.
- **Posted lines never change.** Database triggers refuse an update, a delete, or an entry whose two sides differ. Money is whole cents. Sales tax is rounded once on the whole order shipped so far, half a cent up.
- **One message is one transaction.** Inbox state, version taken and ledger lines are written together or not at all. A test stops the program at every write and gets the same ledger.
- **A person decides what code should not guess.** A lowered quantity or a changed price on billed goods waits for a credit note. A rule is proposed by one role and approved by another.
- **It was counted against a second program.** That one reads only the newest version of each order and shares no code. Over 200 shuffled deliveries with extra copies, some with a stop in the middle, ours matched it in 200. Knowing repeats by message number alone matched in 35. Another 200, run once at the end, gave 200 and 35.

![A waiting order with the reason and the missing rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-version-ledger-posting/docs/detail.png)

## Who runs it this way

This follows the public Infor documentation for ION, the message service between Infor applications. The addresses were opened on 2027-01-01.

- [Delivery is at least once and not in order; a lower variation id must not overwrite a newer one](https://docs.infor.com/inforos/2025.x/en-us/useradminlib_cloud/ioncedg_cloud_osm/isc1444742676148.html)
- [A document is known by tenant, accounting entity, location, document id and revision id](https://docs.infor.com/inforos/2025.x/en-us/useradminlib_cloud/ioncedg_cloud_osm/isc1444312421087.html)
- [A repeat sent under a new message id cannot be found by the id](https://docs.infor.com/inforos/2025.x/en-us/useradminlib_cloud/ioncedg_cloud_osm/cyj1654168822304.html)
- [Retry at reasonable intervals, then stop](https://docs.infor.com/inforos/2025.x/en-us/useradminlib_cloud/ioncedg_cloud_osm/isc1444906399067.html)
- [The headers of a message](https://docs.infor.com/inforos/2025.x/en-us/useradminlib_cloud/ioncedg_cloud_osm/lsm1436532222584.html)
- [Abort the transaction and send a ConfirmBOD](https://docs.infor.com/inforos/2025.x/en-us/useradminlib_cloud/ioncedg_cloud_osm/isc1444655458546.html)
- [The namespace, and disregarding a Sync with the same or a lower variationID](https://docs.infor.com/m3core/2026.10/en-us/useradminlib_cloud/m3cecoreag_cloud/jpp1529923370917.html)
- [Parts of a message, its BODID and the BODID of a reply](https://docs.infor.com/ln/2026.10/en-us/lnesolh/lnstudiointdg/tps1504267854022.html)

The message files are a small version of that form, written for this demo. Posting the difference, the credit note hold and the two-role rule are this project's own design.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI: api.py]
  A --> N[night.py: twelve messages]
  N --> E[engine.py]
  E --> X[xmlmsg.py: read and check]
  E --> D[(SQLite in memory)]
  N --> T[tieout.sql]
  T --> D
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | SQLite, one database per request, SQL in `src/orderpost/sql` |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11.

```bash
cd projects/order-version-ledger-posting
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m orderpost
```

Then open http://localhost:8080. `python -m orderpost.count` repeats the count.

## Technical details

- **Privacy:** every request builds its own database in memory. Nothing a visitor sends is kept.
- **Limits:** one document type, one currency, whole quantities, one unit rule.
- **Tests:** repeats, late versions, version 10 against 9, two sites, waiting and retries, rounding, triggers, and a stop at every write.
- **Assumptions:** each message carries the whole order with the quantity shipped so far.
- **Retries:** an unknown customer or item is tried three more times, after 5, 15 and 60 minutes, then waits for a person.
- **Left out:** sign-in, mapping screens, EDI, credit notes themselves and a real connection. None of them changes which version counts.
- **Main choice:** decide by version and content. Not taken: remembering message numbers only.
- **At ten times the size:** a server database, a lock per order so messages can run in parallel, and resending in batches.
- **On SQL Server:** text becomes `NVARCHAR` and cents `BIGINT`. Triggers become T-SQL with `THROW`. The deferred key needs another check that no line lacks its entry. `BEGIN IMMEDIATE` becomes a transaction that locks the order row.
- **Real connection point:** an ION connection point would fill the inbox table, where `engine.receive` does it now.
- **People's data:** none is held. A real ledger would need a check of the privacy and record-keeping rules where it is stored.
