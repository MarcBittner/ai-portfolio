# Schematic intake and review service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://schematic-intake-review-service.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite or Postgres](https://img.shields.io/badge/SQLite_or_Postgres-336791)](https://www.postgresql.org/)

Upload the parts list and wiring of a circuit board design. The app looks for faults such as
an overheating regulator, proposes a fix, and waits for you to approve it.

**Live demo: [schematic-intake-review-service.demo.tanglement.ai](https://schematic-intake-review-service.demo.tanglement.ai)**

The sample board is made up.

![Findings on the sample board](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/schematic-intake-review-service/docs/main.webp)

## Try it

1. A sample sensor board is loaded with five findings. The affected parts are marked in the parts table.
2. Click a finding and press **Propose a fix**. The page says whether a model or the built-in rules proposed it.
3. Press **Approve**, and do the same for each finding until no finding is open.
4. Press **Get bill of materials** to see the parts list as CSV.
5. Press **Run eval**. To try your own file, paste a KiCad netlist and press **Check this netlist**.

## What it does

| Part | What it does |
|---|---|
| Findings and Review | Regulator heat, capacitor voltage margin, LED current, I2C pull-up and decoupling checks |
| Release | Bill of materials, refused with `409` while a finding is open |
| Parsed parts | The parts, values and fields, with approved changes applied |
| Your own netlist | Paste or upload, up to 200 kB and 500 parts |
| Decisions | What was approved or rejected |
| Eval: planted faults | Plants faults on a clean board and counts what is caught |
| REST API | The page uses it, and `/docs` describes it |

## How the AI is kept honest

- **Code re-checks a proposed change.** It is applied to a copy, and the checks run again. The finding must clear with no new one. Limit: a change to another part can pass, and a figure that fits no real part, such as a thermal figure of 0, passes too.
- **A proposal can change little.** It can set a part value, a voltage rating or a thermal figure, or add a capacitor. The load current field is not editable. Limit: the model's one-line reason is shown unchecked.
- **The design changes on approval.** The server re-checks the change when you approve, and a decided proposal is not decided again. Limit: two approvals at the same moment can lose one change.
- **A proposed change that fails the checks falls back to fixed rules.** The rules try a short list of values. Limit: they can find no fix, and the page then says an engineer is needed.

![A proposed fix waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/schematic-intake-review-service/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page or API client] --> A[FastAPI app]
  A --> P[Netlist reader]
  P --> C[Electrical checks]
  A --> F[Fix proposer]
  F -->|one finding| M[Model endpoint, optional]
  F --> C
  A --> D[(SQLite or Postgres)]
  A --> S[(Disk or S3 files)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its own script |
| Database | SQLite, or Postgres with `DATABASE_URL` |
| Files | Local disk, or S3 with `S3_BUCKET` |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest and `evalrun.py` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/schematic-intake-review-service
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m schemreview.evalrun
uvicorn schemreview.api:app --port 8080    # http://127.0.0.1:8080
```

To use a model, set `LLM_GATEWAY_URL` before you start, and `LLM_MODEL` if the endpoint needs a name. Without it the rules propose the fixes.

## Technical details

- **Rail voltages** are read from net names such as `+3V3` or `+12V`. With other names, some faults are missed and an I2C pull-up can be flagged wrongly.
- **Part data** is read from netlist fields. A part without the field a check needs is skipped, so a release does not mean the board is safe.
- **Simple models:** 50 °C ambient, a 100 pF bus, and a junction limit of 125 °C. Layout and signal integrity are not checked.
- **Model failures:** an unreachable endpoint falls back to the rules. A reply in an unexpected shape can fail the request.
- **Privacy:** the model gets the finding, that part's value and fields, and a visitor id from a forwarding header.
- **Data:** the database keeps the newest 200 designs. Uploaded files are not deleted with them.
- **Tests:** the Postgres test runs only with `TEST_DATABASE_URL`. The S3 path has no test. It needs the `s3` extra.
- **Not included:** accounts, board layout or ordering parts.
