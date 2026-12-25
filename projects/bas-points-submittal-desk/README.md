# Controls points and submittal desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bas-points-submittal-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A controls engineer on a data center job has to pick a controller, check the vendor's sensors
and drives, and prove that the points work before handover. This desk does that from one
points list, for a cooling unit, two chilled water pumps and the power monitoring.

**Live demo: [bas-points-submittal-desk-demo.tanglement.dev](https://bas-points-submittal-desk-demo.tanglement.dev)**

The project, parts and data are invented.

![A vendor submittal with a finding and a comment for each problem](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bas-points-submittal-desk/docs/main.webp)

## Try it

1. Press **Reset sample project**, then open **1. Points and controller** for **CRAH-01**. You see the sequence of operations and 15 points, each with a clause number.
2. Press "Select DC-8". It reads "Does not fit": too few inputs and outputs, and no Modbus RTU. Press **Pick smallest fit** and DC-12 reads "Fits".
3. Open **2. Submittal review**. Revision A reads "Revise and resubmit", with a comment for the vendor on each finding: ranges, a signal, a missing leak detector and a drive on the wrong protocol.
4. Press **Load vendor resubmittal (rev B)**. It reads "Approved".
5. Open **3. Checkout and punch list**. Type a **Field note** on the LEAK row and press **Fail**. It appears on the punch list and in the progress report. **Download points schedule (CSV)** carries the result.

## What it does

The app is one page with three steps.

| Part | What it does |
|---|---|
| 1. Points and controller | Shows the sequence, the points and whether a controller fits |
| 2. Submittal review | Compares what the vendor submitted with the points list, with a CSV of comments |
| 3. Checkout and punch list | Records pass or fail for each point and lists the open items |

## Why it is built this way

- **One points list drives the controller check, the review, the checkout and the export.** Each reads the same invented points. The limit: controller parts and vendor submittals are separate data, and the checkout does not look at either.
- **A controller fits only with 15% spare on each I/O type and the protocols the points need.** The count is rounded up. The limit: network points take no capacity, so the number of devices on a bus is not checked. You can still select a controller that does not fit.
- **The review is fixed rules, not a language model.** It compares signal, range and protocol and writes the comment from the values. The limit: it checks nothing else about a part, and the findings table has no clause column, though the CSV does.
- **A transmitter range that covers the design but is more than three times as wide gets a note.** A wide range costs resolution. A thermistor has a fixed curve, so it gets no note. The limit: a note does not block, and a review with only notes reads "Approved as noted".
- **A failed point needs a note.** The server refuses an empty note or one of only spaces. The limit: a pass needs no note or name, and the page can read ready for acceptance while submittals are still rejected.

![The checkout list with a punch list item and the progress report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bas-points-submittal-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[app.py: FastAPI]
  A --> R[rules.py: fit, review, progress, CSV]
  R --> D[data.py: points, controllers, submittals]
  A --> D
  A --> M[(Results in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic |
| Page | plain HTML, CSS and JavaScript |
| Data | invented records in `data.py` |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/bas-points-submittal-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn pointsdesk.app:app --port 8080
```

Open port 8080 on your machine.

## Technical details

- **Shared state:** selections, revisions and checkout results are held in memory. Visitors share them, and a restart clears them.
- **Privacy:** field notes go to the server and are shown to other visitors. A note holds up to 200 characters.
- **CSV:** spreadsheet formulas in notes are not blocked, so check a downloaded file before opening it in a spreadsheet.
- **API:** the interactive API list is at `/docs`.
- **Tests:** they cover clause numbers, controller choice, review findings, the punch list and the export.
- **Not included:** live BACnet or Modbus communication, drawing files and sign-in.
