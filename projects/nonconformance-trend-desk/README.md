# nonconformance-trend-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://nonconformance-trend-desk-demo.tanglement.dev

![nonconformance trend desk](docs/screenshot.png)

A quality engineer on an aerospace programme has hundreds of nonconformance reports and needs to know which problem is getting worse, where it comes from, and what fixed it before. This desk groups the reports, flags the rising group and shows the closed records most like it. The parts, records and fixes are invented.

## Try it

1. Read the chart at the top. Red points are weeks with more findings than the upper control limit allows.
2. Under **Recurring issues**, press **Investigate** on the first row (marked **Rising**). You see its own chart, the part, revision and station it concentrates on, and what closed similar records.
3. Press **Draft investigation report**. A text draft appears, citing record numbers and leaving the root cause for you to confirm.
4. Under **New finding**, keep the sample sentence in **Describe the finding** and press **Find similar records**. A closed record about the same hole appears with its corrective action.
5. Under **Data and model checks**, read which four records were held back and why, then press **Export clean records (CSV for Power BI)**.

## Why it is built this way

- The chart is a u chart, because findings are counted against a build quantity that changes every week. Its limits come from the first 16 weeks, so a later shift cannot raise its own limit.
- Records are checked against the PLM part list in SQL before any analysis. A bad revision is held back with its reason instead of being counted.
- Similar records are found by shared words, and only closed records with a stated action are quoted. When nothing is close enough it says the finding is new.
- The report is assembled from records, with no language model, so every line in it can be traced.

## Technical details

- Python 3.11 and FastAPI (`/docs`), pandas and NumPy for the weekly counts and limits, SQLite for the PLM join.
- Grouping is k-means on TF-IDF text features plus the part number. The number of groups is picked by silhouette score.
- The page is plain HTML, CSS and JavaScript with an SVG chart. Data is generated from a fixed seed at start, and nothing is saved.
- Tests (pytest, run in CI) cover the held-back records, the planted rising issue, similar-record search and the export.
- Not included: document scanning, a real PLM connection, sign-in. No accuracy figure is claimed, since the records are invented.

```sh
docker build -t nonconformance-trend-desk . && docker run -p 8080:8080 nonconformance-trend-desk
```
