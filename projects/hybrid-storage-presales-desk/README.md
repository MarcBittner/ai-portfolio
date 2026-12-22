# hybrid-storage-presales-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![an opportunity from discovery to sign-off](docs/screenshot.png)

A customer says their file shares, backups or training data are outgrowing what they have, and they want the cloud involved. This takes that opportunity through the whole technical presales cycle on one page: what still has to be asked, which hyperscaler field team to bring in, three designs with their three-year cost, a proof of concept with written pass criteria, and an architecture sign-off that will not go through while anything is unproven and unaccepted.

**Live:** https://hybrid-storage-presales-desk-demo.tanglement.dev. All customers are invented. Prices are round planning figures, not vendor quotes.

## Try it in three minutes

1. The studio opportunity loads first: three sites editing the same files over SMB and NFS. Cloud-native services are marked as not fitting (no namespace at the sites) and the hybrid design is recommended.
2. Open **Lakeside Health**, a backup and archive case with 300 TB to restore first over a 5 Gbps link. The restore check comes back as a condition: the recovery time holds only with local snapshot restore.
3. Press **Request sign-off**. It refuses until you tick what the customer accepts, then writes a brief with one part for executives and one for architects and storage administrators.
4. Open **Cobalt Retail**, where discovery is thin. There is no design yet, only the questions to ask next.

## What is real and what is not

The POC checks for reading one file by path and by object key, immutable snapshot restore after a simulated ransomware run, and age-based tiering run on a small in-memory namespace, not on a storage product. Replication and restore times are arithmetic from the discovery answers at 70% link efficiency. Sustained throughput is never claimed: it stays open until measured on the customer's network.

## Technical details

Python 3.11 and FastAPI, one static page, no model calls and no database.

| Path | What it does |
|---|---|
| `src/desk/qualify.py` | open discovery questions, stage, co-sell motion |
| `src/desk/design.py` | capacity growth, three options, 3-year cost, lifecycle, DR, risks |
| `src/desk/poc.py` | pass criteria and checks |
| `src/desk/signoff.py` | sign-off gate and solution brief |

```bash
pip install -e '.[dev]' && pytest -q
uvicorn desk.api:app --port 8080
```
