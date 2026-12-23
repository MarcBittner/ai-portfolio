# road-speed-feed-checks

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://road-speed-feed-checks-demo.tanglement.dev

![batches held by their checks, and segment speeds](docs/screenshot.png)

A city engineer reads traffic speeds to decide where to act. Those speeds come from GPS points sent by outside feeds, and a feed can break without any error: wrong time zone, wrong unit, rows sent twice, half the vehicles missing. This pipeline checks each hour of each feed and holds back a bad one before it changes a published speed. The roads, vehicles and numbers are invented.

## Try it

1. The page opens with four batches **held**. Press **Inspect** on **Phone app 8:00**. **Times in the hour** reads 0%, and the raw **Time** values have no `Z`, so they are local times being read as UTC.
2. In **Fix** choose **Read times as US Eastern local time** and press **Re-run this batch**. It turns **published** and **batches held** drops to 3.
3. Under **Published segment speeds** set **Quarter hour** to **07:15** and tick **Compare with no checks**. On **River Pkwy east** the published speed is 35.1 mph. Without checks it reads 46.3 on a 45 mph road, because one feed sent km/h.
4. Under **How the files are laid out** set **Segment** to **River Pkwy west**, leave **Hour** at 8 and press **Run street query**. Both layouts find the same rows, but one opens hundreds of files and the other opens one.

## Why it is built this way

- The unit of holding is one feed for one hour. A broken release upstream costs that hour, not the whole morning, and it can be rerun alone.
- A fix is chosen by a person and the checks run again. A wrong fix leaves the batch held, so nothing is published on a guess.
- A segment with fewer than three vehicles in a quarter hour gets no speed. An empty cell is safer than a number from one car.
- The app runs the rules in pandas, which fits a small web service. The same cleaning and aggregation is also written as a PySpark job, and a test requires both to give the same speeds.

## Technical details

- Python 3.11, pandas, pyarrow, FastAPI (`/docs`). One static page, no build step.
- `pipeline.py`: time and unit cleaning, nearest-segment matching within 25 m, five batch checks, 15-minute median speeds. `/api/speeds.geojson` returns a quarter hour as GeoJSON.
- `spark_job.py`: the same cleaning, matching and aggregation in PySpark, reading and writing Parquet. The five checks are not ported: the job is told which batches are held.
- `storage.py` writes the matched points twice as Parquet and measures the same query on both layouts.
- Tests: pytest for each planted fault, the fixes, the layout query and the API, plus the Spark parity test on local Spark with Java from the `jdk4py` package.
- Not included: a run on Databricks or S3, a scheduler, sign-in, map matching that follows a vehicle's path, a learned model.

```sh
docker build -t road-speed-feed-checks . && docker run -p 8080:8080 road-speed-feed-checks
```
