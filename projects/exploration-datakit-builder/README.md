# exploration-datakit-builder

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://exploration-datakit-builder-demo.tanglement.dev

![map of drill holes coloured by copper grade beside the data set built from them](docs/screenshot.png)

A geologist looking for copper or cobalt gets lab results as files that do not agree with each other: different column names, parts per million in one and percent in another, feet in one and metres in another, and typing mistakes. This tool turns them into one checked set of drill data, then builds the slice the geologist asks for, as a map and a download. The prospects, holes, results and notes are invented.

## Try it

1. On **Data sets**, look at the map. South Basin is grey, and a warning says **lab_b_results.csv is not loaded**.
2. Open **Incoming files** and press **Load file**. It reads **37 of 41 rows loaded, 4 held**, and shows how each column and unit was converted.
3. Under **Held for a person**, in row 13 change **hole** from `kd-0I9` to `KD019` and press **Apply fix**. It now reads **38 of 41 rows loaded, 3 held**.
4. Return to **Data sets**: South Basin has colour. Press **Build data set**. The sentence fills in the filter: copper, at least 1 %, North Ridge, down to 200 m. Press **Download data set** for CSV and GeoJSON files.
5. Open **Field notes** and press **Search notes**. A search for copper also finds notes that only name a copper mineral.

## Why it is built this way

- A bad row is held with its reason, never guessed at. A column with no unit in its name is not used.
- Every value in a data set names the lab file and row it came from, and the download says what was left out.
- A language model may read the typed request, but code checks its answer: a number the person did not type, or a condition left out, falls back to fixed rules. The screen says which one read it.
- The screen, the download and the JSON API (`/api/datakit?element=cu&min_pct=1`) use one filter, so people and programs get the same rows.

## Technical details

- Python 3.11 and Django 5 served by gunicorn, with a SQLite database rebuilt at each start. Visitors share it.
- React 18 and TypeScript, built with Vite. The map is SVG in projected (UTM) coordinates.
- Note search is BM25 with a short mineral synonym list.
- Tests: pytest for column mapping, row checks, fixes, filters, the download, coordinate conversion, request reading and note search; Vitest for the map and filter helpers.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the fixed rules are used.
- Not included: sign-in, file upload, a map background, 3D hole paths (holes are treated as vertical points), background job scheduling and cloud storage.

```sh
docker build -t exploration-datakit-builder . && docker run -p 8080:8080 exploration-datakit-builder
```
