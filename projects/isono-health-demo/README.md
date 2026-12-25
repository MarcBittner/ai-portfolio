# Scan upload and review pipeline

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A clinic scanner can lose its connection halfway through sending a breast ultrasound scan.
This app simulates how the scan still arrives once and intact, who may open it, and how allowed and refused access is recorded.

There is no live demo; run it on your own machine. All clinics, patients, scans and scores are invented. It is not a medical product.

![Clinics, devices and scans after a resumed upload](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/isono-health-demo/docs/main.webp)

## Try it

Start the app with the commands under Run it, then:

1. Press **Corrupt a chunk**. One chunk is rejected, sent again, and the scan reaches indexed.
2. Press **Offline mid-upload**, then **Bring device online** on the Northgate Clinic card. The upload resumes from chunk 4.
3. Press **Duplicate upload**. The same data is sent twice and the scan count does not rise for the second pass.
4. Open **2. Viewer**, choose SCN-0001 and press **Open scan** twice: a cache miss, then a hit.
5. Set **Acting as** to kim.frontdesk and press **Open scan**. Access is denied.

## Screens

| Screen | What it does |
|---|---|
| **1. Device queue and upload** | Three clinics and their devices, buttons that break an upload, and each scan with its stages |
| **2. Viewer** | Four viewing planes of a generated test volume with a slice slider, load time and storage tier |
| **3. Ops and compliance** | Upload failure budget, a role test, the failed-upload queue, a model promotion gate, the audit log and a cloud layout file |

## Why it is built this way

- **A scan is identified by its id and checksum.**  The limit: state is held in memory, so a restart forgets it.
- **The upload stores a chunk only after its SHA-256 digest matches.** The simulated device makes up to three attempts, waiting longer after each failure, then parks the scan in a failed queue. The limit: the sender supplies the digest, and a chunk sent again for a stored or finished scan is not checked.
- **Access to an image is checked by role.** A clinician opens scans from their own clinic. Refusals by role and successful openings are logged. The limit: the caller names the user in a header with no sign-in, and the scan detail view, which shows the invented name and birth date, has no role check.
- **A model version needs a passing evaluation to be promoted.** The limit: the scores are a fixed table and no model runs.

![The viewer and audit of an access decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/isono-health-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Simulated device] -->|chunks| U[Upload API]
  U --> V[Checksum check]
  V --> S[Simulated stages]
  S --> I[Indexed scan]
  I --> W[Viewer in the browser]
  U --> Q[Failed queue]
  I --> L[Audit log]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Viewer | TypeScript drawing on a canvas |
| State | In memory |
| Infrastructure | A Terraform file, shown and not applied |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or newer and Node 20.

```bash
cd projects/isono-health-demo/web
npm ci
npm test
npm run typecheck
npx tsc -p tsconfig.build.json --outDir ../src/isono_health/static/js
cd ..
pip install -e ".[dev]"
pytest
PYTHONPATH=src uvicorn isono_health.api:app --port 8080
```

Open http://localhost:8080 in a browser.

## Technical details

- **Simulated:** removing identity, converting and indexing are steps with fixed times. No real image is processed.
- **Data:** the server starts with 30 invented scans. The volume is drawn in the browser from a seed.
- **Cache:** ten scans. A scan out of the cache is shown a load time set by its size and storage tier: hot, after 30 days nearline, after 90 days coldline.
- **Access:** radiologists and operations staff may manage uploads, see the audit log and promote a model. The upload calls themselves carry no role check.
- **Sessions:** the server keeps the 200 most recently used simulations.
- **Not included:** sign-in, real storage, real de-identification, any medical image and any compliance claim.