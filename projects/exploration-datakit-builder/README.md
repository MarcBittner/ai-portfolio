# Exploration data sets on request

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://exploration-datakit-builder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A geologist gets drilling lab results as files that disagree: different column names, different
units and typing mistakes. This app turns them into one checked set of drill data and builds the
slice the geologist asks for, as a map and a download.

**Live demo: [exploration-datakit-builder-demo.tanglement.dev](https://exploration-datakit-builder-demo.tanglement.dev)**

The prospects, holes, results and notes are invented.

![Map of drill holes coloured by copper grade beside the data set](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exploration-datakit-builder/docs/main.webp)

## Try it

1. Press **Reset sample data**. On **Data sets**, South Basin is grey and a warning says `lab_b_results.csv` is not loaded.
2. Open **Incoming files** and press **Load file**. It reads "37 of 41 rows loaded, 4 held" and shows how each column and unit was converted.
3. Under **Held for a person**, in row 13 change the `hole` field to `KD019` and press **Apply fix**. It now reads 38 loaded, 3 held.
4. Return to **Data sets** and press **Build data set**. The sample sentence fills the filter: copper, grade 1, North Ridge, down to 200 m. Press **Download data set** for CSV and GeoJSON files.
5. Open **Field notes** and press **Search notes**. A search for copper also finds notes that only name a copper mineral.

## Screens

| Screen | What it does |
|---|---|
| Data sets | Request box, filters, hole map with a drag box, totals, rows and download |
| Incoming files | File preview, column conversions and held rows to fix |
| Field notes | Ranked search over 14 field notes |

## How the AI is kept honest

- **Each interval carries its source file.** The file name travels into the download. The limit: hole positions in `collars.csv` come from the seeded survey and carry no source.
- **Code checks the model's reading of a request.** A prospect name from the model that is not on the list is not used. The limit: a wrong element, another real prospect or a typed number in the wrong field can pass.
- **One filter serves screen, download and JSON.** The limit: the table and the JSON list only the first 25 intervals, while the download holds the full set.

![Held rows from a lab file, each with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exploration-datakit-builder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> D[Django views]
  F[Lab files] --> P[pipeline.py: load and fix]
  D --> P
  P --> I[ingest.py: mapping and checks]
  P --> S[(Database file)]
  D --> Q[query.py: filter and download]
  Q --> S
  D --> K[ask.py: request reader]
  K -->|optional| M[Model gateway]
  D --> N[notes.py: BM25 search]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, Django 5, gunicorn, WhiteNoise |
| Page | TypeScript, React 18, Vite, with an SVG map |
| Data | A database file through `django.db.backends.sqlite3` |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or newer and Node 22. Run from this folder, then open http://localhost:8080.

```bash
export DJANGO_SETTINGS_MODULE=datakit.settings
cd web && npm ci && npm test && npm run build && cd ..
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
sh start.sh
```

## Technical details

- **Shared state:** there is no sign-in and one database, so one visitor's load, fix or reset changes the data for the others. `start.sh` rebuilds it at each start.
- **Model:** set `LLM_GATEWAY_URL` to use one. It receives the request text, cut to 300 characters, and the prospect names, with no API key and no model name.
- **Fixes:** an edited row runs through the same checks again.
- **Note search:** BM25 with a short list of synonyms. It returns up to five notes as written.
- **Map:** drawn from projected UTM coordinates, with longitude and latitude computed for the download.
- **Not included:** file upload, a map background, 3D hole paths, background jobs and cloud storage.
