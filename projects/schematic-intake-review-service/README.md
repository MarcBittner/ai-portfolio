# schematic-intake-review-service

![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg) ![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API%20%2B%20page-009688.svg) ![Postgres](https://img.shields.io/badge/Postgres-or%20SQLite-336791.svg)

**Live:** https://schematic-intake-review-service.demo.tanglement.ai

The first step in turning an existing schematic into a board you can manufacture. Upload a KiCad netlist. The service stores its parts and nets, runs electrical checks (regulator heat, capacitor voltage margin, LED current, I2C pull-up timing, decoupling), asks a model to propose a fix, re-checks that fix, and waits for a person to approve it. The bill of materials is released only when no finding is open. All boards are invented.

![Findings on the sample board with a verified fix waiting for approval](docs/screenshot.png)

## Try it (about three minutes)

1. A sensor board is already loaded, with its findings listed and the affected parts highlighted.
2. Pick a finding and press **Propose a fix**. The page says whether a model or the built-in rules proposed it, and why a model answer was thrown away if it was.
3. Press **Approve**. The stored design changes and every check runs again.
4. Clear the rest, then press **Get bill of materials**.
5. Paste or upload your own KiCad netlist, or press **Run eval** to see how many planted faults are caught.

## Why it is built this way

- **Physics decides, the model proposes.** Each finding is a calculation you can read. A model suggestion is applied to a copy of the design and all checks run again; it can be approved only if the finding clears and nothing new appears.
- **The model cannot move the goalposts.** It may change a part value, rating or package. It may not edit the load current the design has to supply.
- **A person approves.** Nothing changes without a click, and a decision can be made only once.
- **The API is the product.** The page uses the same REST endpoints another tool would, documented at `/docs`.
- **One service, two backing stores.** Postgres and S3 when configured, SQLite and local disk when not, so it runs on a laptop with nothing else installed.

## Run it

```bash
cd projects/schematic-intake-review-service
pip install -e ".[dev]"
uvicorn schemreview.api:app --port 8080      # http://127.0.0.1:8080
pytest -q
PYTHONPATH=src python -m schemreview.evalrun # planted-fault eval, exits 1 on a miss
```

| Setting | Effect |
| --- | --- |
| `LLM_GATEWAY_URL` | OpenAI-compatible endpoint for fix proposals (`LLM_MODEL` picks the model) |
| `DATABASE_URL` | `postgresql://...` stores designs in Postgres |
| `S3_BUCKET` | keeps uploaded files in S3 (`pip install -e ".[s3]"`) |

## Technical details

| Piece | File |
| --- | --- |
| KiCad netlist (S-expression) reader, with size and part limits | `src/schemreview/netlist.py` |
| Electrical checks and change verification | `src/schemreview/physics.py` |
| Model proposal, validation and rule fallback | `src/schemreview/proposer.py` |
| Postgres or SQLite records, S3 or disk files | `src/schemreview/store.py` |
| REST API and Prometheus metrics (`/metrics`) | `src/schemreview/api.py` |
| Planted-fault eval | `src/schemreview/evalrun.py` |

| Endpoint | What it does |
| --- | --- |
| `POST /api/designs` | parse, store and check a netlist |
| `GET /api/designs/{id}` | parts, nets, findings, proposals |
| `POST /api/designs/{id}/proposals` | propose a fix for one finding |
| `POST /api/proposals/{id}/decision` | approve or reject |
| `GET /api/designs/{id}/release` | bill of materials as CSV, `409` while findings are open |

The live demo uses SQLite and local disk and keeps only the newest 200 designs. The Postgres path is covered by a test (`TEST_DATABASE_URL`); the S3 path has not been run against a real bucket.

Limits: a netlist has no geometry, so layout, impedance and signal integrity are not checked. The models are first-order (fixed 50 °C ambient, 100 pF bus, one thermal resistance per package) and part parameters are read from netlist fields. The eval shows the checks do what they claim on the planted cases, not that they would find every fault on a production board.
