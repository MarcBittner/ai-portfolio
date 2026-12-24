# Floor Plan Review Portal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://floorplan-review-portal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When software proposes a floor plan, someone who can read a drawing still has to say
which of two proposals is better, what is wrong with each, and which automatic warnings matter.
This is a small browser portal for that job, with no drawing program needed.

**Live demo: [floorplan-review-portal-demo.tanglement.dev](https://floorplan-review-portal-demo.tanglement.dev)**

The design prompts, the plans and the answer key are invented.

![Two floor plans for the same design prompt side by side, with rating fields below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/floorplan-review-portal/docs/main.webp)

## Try it

1. Choose a **Design prompt**, read it, and compare **Solution** A with B. Each has a **DXF** download and a **PDF design report**.
2. Rate both on **Physical fit**, **Code soundness**, **Completeness** and **Usability**. Pick a **Preferred solution**, write at least 20 characters on the most important flaws, and press **Show automated check results**.
3. Mark each result **real, major**, **real, minor** or **false alarm**. Click a result to see it on the drawing.
4. Confirm or change the **Final preference** and press **Submit review**. You see how many marks match the answer key and why one plan is better. **Download review record (PDF)** keeps it.
5. Under **Check your own drawing**, upload a DXF you downloaded, changed or not. The same checks run on it.

## What it does

| Part | What it does |
|---|---|
| Design prompt | Two jobs: a barrier-free suite and a two-bedroom laneway house |
| Judge each solution | Ratings, a preference and a written summary, before the warnings appear |
| Triage each automated check result | A verdict on each warning, with the room or door marked on the plan |
| Against the answer key | Your marks beside the key, and the reason for the preferred plan |
| Check your own drawing | The same checks on an uploaded DXF |

## Why it is built this way

- **Your judgment comes first.** For the two plans on screen, the warnings appear after you have rated both, and the key after each warning is marked. Limit: **Check your own drawing** is open from the start, so a downloaded plan uploaded there lists its warnings at once. Someone who calls the API directly can read the key with an empty review.
- **Some warnings are wrong on purpose.** In the barrier-free suite the key calls four of nine results false alarms. A storage room without a window is one. Limit: the key is one invented opinion with a fixed rule per kind of warning.
- **The checks read the drawing file.** Each plan is written to DXF and read back before it is shown or checked, so a file you upload is judged by the same code. Limit: a room is read as the rectangle around its outline, so an L-shaped room counts as a full one.
- **An edited drawing gets its own result.** With the barrier-free prompt chosen, make the living room 1,000 mm wide and it is flagged as too narrow for a wheelchair to turn. Limit: doors and windows need the extra data this app writes into its files. Circles on those layers without that data are refused. Other shapes there, such as arcs, are accepted and ignored.

![Check results marked by the reviewer beside the answer key](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/floorplan-review-portal/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  T[Prompts and plans in code] --> W[DXF writer]
  W --> R[DXF reader]
  U[Uploaded DXF] --> R
  R -->|rooms, doors, windows| B
  R --> C[Checks] --> K[Answer key and score] --> P[PDF review record]
  A --> C
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with SVG drawings, no framework |
| API | Python 3.11, FastAPI, Pydantic |
| Drawings | `ezdxf` to write and read DXF |
| Reports | `fpdf2` for the PDF files |
| Tests | pytest |

## Run it

Needs Python 3.11. No database and no key.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn floorplan_review.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Privacy:** there are no accounts. Reviews and uploaded drawings are used for one answer and not stored.
- **Uploads:** up to 200,000 bytes. A file that is not a readable DXF, or has no room outlines, is refused with a reason.
- **Layers:** `ROOMS`, `ROOM_NAMES`, `DOORS` and `WINDOWS`. A room outline without a name becomes "Room 1" and so on.
- **Checks:** missing rooms, overlaps, room area, turning space, windows, daylight, door widths, rooms with no way in, and bedrooms reached through another bedroom.
- **Limits:** the thresholds are examples, not a building code. The plans are single-storey rectangles.
- **Tests:** the DXF round trip, the planted flaws, the score, the PDF files and refused uploads.
- **Not included:** sign-in, saved reviews and 3D files.
