# Integration flow console

A small console for keeping orders, shipments and tracking data moving between a web shop, an ERP and a
warehouse (3PL) provider. Each flow is **configuration**: field mappings, lookup tables and a connector. When a run
fails you see which field broke, fix the mapping or lookup table, and re-run it without touching code.

## Try it (about 3 minutes)
1. Run **Clean order**: every step is listed, and the ERP record shows the mapped fields.
2. Run **Order with a new product SKU**: it fails on the SKU lookup, and the flow shows an alert.
3. In the error box add the missing lookup entry, press **Re-run**: the stuck order goes through and the alert clears.
4. Run the clean order again: it is recognised as a duplicate and nothing is written twice.
5. Run the **Released order** samples: the 3PL receives a SOAP envelope; the AU order fails because no warehouse is mapped.
6. Run the **Tracking file** samples: an SFTP CSV is mapped back to the shop; a malformed date is caught per field.

## What it shows
- **Flow configuration**: three flows (webhook to REST, ERP event to SOAP, SFTP file to REST), each switchable on and off.
- **Field mapping and transformations**: source paths, joins, defaults, required or optional fields, dynamic lookup tables and a small set of named transforms.
- **Connector management**: REST, SOAP, webhook and SFTP payload shapes. The endpoints are simulated in memory, so no real shop, ERP or 3PL is called.
- **Visibility and triage**: per-flow health, alerts for open failures, a run log with every step, and a fix-then-re-run loop.

## Technical details
- Python 3.11, FastAPI, one static page; state is in memory and resets on restart or with **Reset demo**.
- `flowconsole/catalog.py`: flows, lookup tables, samples (configuration only). `engine.py`: mapping, run log, duplicate guard, SOAP and CSV handling. `api.py`: HTTP.
- Transforms are a fixed whitelist (`upper`, `trim`, `money_cents`, `date_iso`, `int`); there is no user code execution.
- Duplicates are detected on a per-flow key (order id, order reference or file name).
- `pytest -q` and `ruff check src tests` from this directory.
