# indirect-tax-integration-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![documents with tax exceptions](docs/screenshot.png)

A tax systems team has to get the right sales tax, VAT or GST onto every invoice and purchase before it reaches the accounting ledger. This desk checks each document, stops the wrong ones, says why, and lets the team fix them without posting anything twice. All companies, documents and rates are invented or simplified.

## Try it

1. Press **Reset sample data**. The tiles show 3 blocked exceptions, 5 ready to post and 0 posted.
2. Press **Post all ready**. Four documents post and the accounting system times out on INV-1005. Press **INV-1005**, then **Retry posting**, then **Send again**: it answers that nothing posted twice.
3. Press **INV-1002** to read how the tax was decided: the exemption certificate expired. Press **Add certificate**, then **Post to ERP**.
4. Under **Tax rule change**, press **Run regression**: only INV-1006 would change. Type `Sam` in **Approver name** and press **Approve and publish**: you are refused, because Sam proposed it. Type `Riley` and press it again.
5. Press **INV-1006**, press **Re-issue in billing with 1125.00 USD**, then **Post to ERP**.

## Why it is built this way

- A document with a missing rule, a bad certificate or a tax difference cannot post. Fixing it at the source is cheaper than correcting a filed return.
- Each posting carries a key made from the document number, so retrying after a lost reply is safe.
- A rule change is run against every document before approval, and shows which posted ones would need an adjustment.
- The author of a change cannot approve it, and each audit entry includes a hash of the one before.

## Technical details

- Python 3.11 and FastAPI REST API (`/docs`), with one HTML page and no front-end build.
- `engine.py` decides the tax and records each step. `store.py` holds the ledger, approvals and audit log.
- Money is calculated in `Decimal` and rounded half up.
- Tests: pytest covers the exceptions, the certificate fix, the retry, the approval rule and bad rates.
- Data is held in memory, resets on restart and is shared by visitors.
- Not included: a commercial tax engine, live ERP or billing connections, returns, e-invoicing, sign-in.

```sh
docker build -t indirect-tax-integration-desk . && docker run -p 8080:8080 indirect-tax-integration-desk
```
