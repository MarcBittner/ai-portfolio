# hybrid-storage-presales-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://hybrid-storage-presales-desk-demo.tanglement.dev

![three storage designs compared with their three-year cost](docs/screenshot.png)

A customer's file shares, backups or training data are outgrowing what they have, and a presales engineer must take that from first questions to an approved design. This desk holds the whole cycle on one page: open questions, three designs with three-year cost, a proof of concept and sign-off. All customers are invented and prices are round planning figures.

## Try it
1. The studio case loads first. Under **3. Design and 3-year cost**, the hybrid design is recommended, and the cloud-only option is marked as having no shared namespace at the three sites.
2. Press **Lakeside Health: backup archive**. A restore over the network would take 190 hours against a 48 hour target, so a local restore path is required.
3. Press **Request sign-off**. It answers **Not signed off** and lists what is unproven. Tick both **Customer accepts** boxes and press it again.
4. Press **Cobalt Retail: analytics**. Discovery is 29% complete, so the page lists the questions to ask next and offers no design.

## Why it is built this way
- No design is offered until the facts that size it are known.
- Every proof of concept check has a written pass criterion. A failed check cannot be accepted away.
- Sustained throughput is never claimed. It stays open until measured on the customer's network.

## Technical details
- Python 3.11, FastAPI, one static page, no model calls and no database.
- `src/desk/`: `qualify.py` (open questions, co-sell steps), `design.py` (growth, options, cost, disaster recovery, risks), `poc.py` (checks), `signoff.py` (gate and solution brief).
- The file and object, snapshot restore and tiering checks run on a small in-memory namespace, not a storage product. Replication and restore times are arithmetic at 70% link efficiency.
- Tests (pytest) cover the sign-off gate, incomplete discovery, snapshot immutability, growth and transfer times and bad input.
- Not included: vendor quotes, egress and request charges, real storage.

```sh
cd projects/hybrid-storage-presales-desk && docker build -t hybrid-storage-presales-desk . && docker run -p 8080:8080 hybrid-storage-presales-desk
```
