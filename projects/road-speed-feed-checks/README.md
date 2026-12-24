# Road Speed Feed Checks

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://road-speed-feed-checks-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![PySpark](https://img.shields.io/badge/PySpark-E25A1C?logo=apachespark&logoColor=white)](https://spark.apache.org/)

A city engineer uses road speeds to decide where to act. The speeds come from GPS points sent by
outside feeds, and a feed can go wrong without an error: wrong time zone, wrong unit, rows sent
twice, vehicles missing. This app checks each hour of each feed and holds a bad one back.

**Live demo: [road-speed-feed-checks-demo.tanglement.dev](https://road-speed-feed-checks-demo.tanglement.dev)**

The roads, vehicles and numbers are invented.

![Nine feed batches, four of them held by a failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/road-speed-feed-checks/docs/main.webp)

## Try it

1. The page opens with four batches held. Press **Inspect** on "Phone app 8:00". **Times in the hour** is 0%, and the raw times have no Z at the end: they are local times being read as UTC.
2. Set **Fix** to **Convert speed from km/h to mph** and press **Re-run this batch**. It stays held, because that is the wrong fix. Now choose **Read times as US Eastern local time** and run it again. It is published, and three batches are left on hold.
3. Under **Published segment speeds**, set **Quarter hour** to 07:15 and tick **Compare with no checks**. **River Pkwy east** has a published speed of 35.1 mph. Without checks it would be 46.3 on a 45 mph road, because one feed sent km/h.
4. Under **How the files are laid out**, set **Segment** to **River Pkwy west** and press **Run street query**. Both layouts find the same 146 rows. One opens 466 files, the other opens 1.

## What it does

| Part | What it does |
|---|---|
| Feed batches | Shows each feed and hour, published or held, with the check that failed |
| Batch detail | Shows the five checks, the first raw rows and a choice of fix |
| Published segment speeds | Maps the 15-minute speeds, next to what no checks would give, with a GeoJSON download |
| How the files are laid out | Times the same query on two ways of storing the points |

## Why it is built this way

- **One bad hour does not hold up the morning.** A batch is one feed for one hour, and it is held and re-run alone. The other feeds still publish for that hour, with fewer vehicles behind each speed.
- **A person picks the fix, and the checks run again.** On the four faulty sample batches, each wrong fix left the batch held. Only a low row count can be waved through, and it is then marked "published with gap".
- **The unit check compares the feeds with each other.** A feed in km/h stands out next to two in mph. If two of the three were wrong in the same way, the good one would be held instead.
- **Too few vehicles means no speed.** A road with fewer than three vehicles in a quarter hour shows the reason, not a number. Three is a low bar: it limits the noise and does not remove it.
- **The Spark job is held to the same answer.** A test runs the PySpark version on the same points and needs the same vehicle counts, with speeds within 0.11 mph. The five batch checks are not in the Spark version, so it must be told which batches are held.

![Published speeds beside the speeds with no checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/road-speed-feed-checks/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Three feeds, three hours] --> C[Clean times and units, match to roads]
  C --> K{Five checks per batch}
  K -->|pass| S[15-minute speeds]
  K -->|fail| H[Held]
  H -->|a person picks a fix| C
  S --> A[FastAPI] --> P[Page and GeoJSON]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One static HTML page, no build step |
| Server | Python 3.11, FastAPI |
| Data | pandas and pyarrow, with Parquet files for the layout comparison |
| Spark | PySpark, the same cleaning and speeds as a batch job |
| Tests | pytest, with Spark run locally through `jdk4py` |

## Run it

Needs Python 3.11. No database and no key.

```bash
cd projects/road-speed-feed-checks
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn roadfeed.api:app --port 8080   # http://localhost:8080
```

Keep the install editable: the server finds its page in the project folder. For another place, set `WEB_DIR`.

## Technical details

- **Privacy:** no sign-in and no database. The chosen fixes live in the page and go with each request.
- **Matching:** a point belongs to the nearest road within 25 m. It does not follow a vehicle's path, so a point near a crossing can land on the wrong street.
- **Checks:** share of times inside the hour, share of rows sent twice, speed compared with the other feeds, share of points on a road, and row count. The limits are in `src/roadfeed/pipeline.py`.
- **Speeds:** the median of the points, for each road and quarter hour. `/api/speeds.geojson` returns one quarter hour.
- **Data:** one weekday morning on 12 road segments, made from fixed seeds with four faults planted.
- **Tests:** each planted fault, the fixes, the layout query, the API and the Spark match.
- **Not included:** live feeds, a scheduler, sign-in, and a run of the Spark job on a cluster.
