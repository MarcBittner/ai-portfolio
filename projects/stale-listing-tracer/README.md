# Stale listing tracer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stale-listing-tracer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A home goes pending, but search still says For sale, and buyers keep asking for tours. For the
engineer on call, this tool reads the log of a listing site and finds the step where the update got
lost. It repairs a copy of the data in the right order and compares code changes that would stop it.

**Live demo: [stale-listing-tracer-demo.tanglement.dev](https://stale-listing-tracer-demo.tanglement.dev)**

All homes, prices and log lines are invented.

![A home that is pending in the feed and for sale on three screens](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stale-listing-tracer/docs/screenshot.png)

## Try it

1. The first home, on **Alder Court**, is open. The feed says Pending. Search results, home page and agent dashboard all say For sale. Press **See which step broke**. The listing store is marked **broke here**, with the two log lines that prove it.
2. Press **Clear saved page**. The home stays wrong, and the screen says why: the store itself holds the old version.
3. Press **Run the repair plan**. The store is repaired first, then the index is copied from it, and all three screens turn right.
4. Under **Will it hold?** press **Send the old message again**. The repair is undone. Press **Run the repair plan** once more, tick **Refuse older versions**, and send it again. This time it is refused.
5. Open **Stop it happening again**. The advice is one timer job, 4 days of work. Set **Every screen right within** to 2 min: the advice becomes three smaller changes, and one home is named that they cannot save.

## Screens

| Screen | What it does |
|---|---|
| Wrong homes | Shows each home as buyers and agents see it, the step that broke, the log lines behind that, and the repairs |
| Stop it happening again | Replays the log under all 32 sets of five code changes and advises the one with the fewest late homes inside your read limit, then the fewest days |
| Use your own log | Takes pasted lines or a file, counts the lines it could not use and names the first 20 |

## Why it is built this way

- **The first broken step gets the blame.** The trace follows feed, store, index and page, and the repair plan starts at the first one that is wrong. Where the log does not show a cause, the screen says so.
- **One set of handlers does it all.** The sample is a schedule of delays and failures. The code that ran it also runs the repairs and the replays. It is a small model of a listing site, not a real one.
- **Advice needs proof.** Before it advises, the tool replays the log with no change switched on. If a line comes out different, it gives no advice. It speaks for the hour in the log, not for tomorrow.
- **A fix can do harm.** Trying failed writes again, on its own, breaks a home that had already healed, because an old version lands on a newer one. That is one home in the sample; your log may hold none.
- **A contradiction goes back to the feed.** When the feed sends the newest version number with two contents, as for the home on Maple Bend, no repair is offered. A person has to ask.

![Advice for a two minute target, with the replayed results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stale-listing-tracer/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React app, keeps the log and the list of repairs] -->|log, repairs, target| A[FastAPI]
  A --> P[Log reader]
  P --> R[Repairs on a rebuilt copy]
  R --> T[Trace per home]
  P --> S[Replay under 32 sets of changes]
  S --> C[Fewest late homes, then fewest days]
  R --- H[Pipeline handlers: SQLite store and index, page cache]
  S --- H
```

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, React 18, Vite |
| API | Python 3.11, FastAPI, Pydantic |
| Pipeline | SQLite in memory for the store and the index, a Python dictionary for the page cache |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Docker.

```bash
docker build -t stale-listing-tracer .
docker run -p 8080:8080 stale-listing-tracer
```

Then open `http://localhost:8080`.

## Technical details

- **Privacy:** the server stores nothing. The browser tab keeps the log and the repairs. One visitor does not see the repairs of another, and a server restart does not lose them.
- **Limits:** 5,000 usable lines and 1.5 MB per log. Advice needs a log of at most 24 hours. The clocks of the services must agree.
- **Assumptions in the replay:** a second attempt comes after 30 seconds and works. So does each repair by the timer. The timer is tried with three start times, and the worst result counts.
- **Costs:** the days of work are starting values. Change them and the advice is worked out again.
- **Data:** one hour, 30 homes and 530 log lines, made from a fixed seed. **Reset sample data** brings it back.
- **Tests:** small logs worked out by hand for six faults, and 40 random logs that must replay line for line and be fully repaired.
- **Not included:** sign-in, a connection to a live pipeline, and log formats other than the one on the **Use your own log** screen.
