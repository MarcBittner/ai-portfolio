# Field Outage Design Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://field-outage-design-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-437291)](https://openjdk.org/projects/jdk/21/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A connected product can run well with a few hundred pilot devices and lose data at launch, on the first day something is down. This app reads the device settings, the Terraform and the SQL of such a product, plays three bad days at launch size, and finds the cheapest set of fixes that keeps every reading.

**Live demo: [field-outage-design-review-demo.tanglement.dev](https://field-outage-design-review-demo.tanglement.dev)**

All products, fleets and costs are invented.

![The verdict and the way of a reading from device to table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-outage-design-review/docs/screenshot.png)

## Try it

1. Open **Cold-room probes**. It reads **Do not launch 40,000 devices on this design**, and four of the five steps from device to table break. Each names its file and line.
2. Under **What to change**, tick **Open the gateway to the account limit**. The backlog now reaches the database, and **Function to database** turns from **Holds** to **Breaks**.
3. Press **Find the cheapest fixes that pass**. Five fixes for 7.5 days make it **Ready for 40,000 devices**. Each row says what goes wrong without it.
4. Set **Launch fleet** to `60000` and press the button again. **Spread the fleet over the interval** joins the list, because an open gateway no longer absorbs a fleet that reports in one second.
5. Set **Launch fleet** back to `40000`, tick **Firmware is frozen** and press the button once more. No set of fixes keeps the 45-minute promise. The app offers the longest one that holds: **Promise 26 minutes instead**.

## What it does

| Part | What it does |
|---|---|
| The way of a reading | Compares what the design has at five steps with what the worst drill asks |
| Three drills at launch size | Normal day, cloud unreachable, database down: readings waiting, lost and parked over time, and the largest fleet that passes |
| What to change | Eleven fixes with editable costs, picked by hand or by search |
| What breaks, and where | Each problem with its sum, file and line |
| The files under review | Edit or paste `device.h`, `ingest.tf` and `readings.sql`, see the patch, download a decision record |

## Why it is built this way

- **It reads the files, not a form.** The app follows the event source mapping in the Terraform to the queue, the function and the database.
- **It never guesses.** A value it cannot read stops the review with the file and line. A setting the file leaves out takes the AWS default, and the page lists it.
- **Failures move, so the whole path is played again.** Every fix is applied to the text, read back and simulated.
- **The advice is a search, not a rule of thumb.** Sets of fixes are tried in order of cost, and the first that passes wins.
- **Repeats are checked in the SQL.** A key counts only if it is made of values the device sends, and the insert must use it.

![The cheapest fixes, each with what happens without it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-outage-design-review/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|files, promise, costs| H[Java HTTP server]
  H --> R[Readers: device.h, Terraform, SQL]
  R --> D[Design record]
  D --> S[Simulator: three drills]
  S --> V[Review: verdict and findings]
  P[Planner: sets in order of cost] --> F[Fixes edit the files]
  H --> P
  F --> R
  V --> P
```

## Stack

| Layer | Choice |
|---|---|
| Service | Java 21 with the JDK's own HTTP server, no outside library |
| Page | TypeScript, React 18, Vite |
| Tests | A small Java test runner in `src/test`, and Vitest |
| Build | Gradle, npm, one Docker image |

## Run it

Needs Docker.

```bash
docker build -t field-outage-design-review .
docker run -p 8080:8080 field-outage-design-review
```

Or with Java 21, Gradle 8 and Node 22, on port 8080:

```bash
(cd web && npm ci && npm run build && npm test)
gradle test
gradle run
```

## Technical details

- **Privacy:** the server keeps no state and stores no file. Your work stays in your browser, so visitors cannot change each other's and a restart loses nothing. **Reset sample data** clears it.
- **Simulation:** one step is one second. A sample of 1,000 to 4,000 devices stands for a larger fleet. It models back-off, jitter, the ring buffer, gateway rate and burst, receive counts, the visibility timeout, the in-flight limit, worker growth, connections and row rate.
- **Simplified:** batches count as full, a refused call takes as long as a good one, and the slowdown AWS applies to a failing event source is left out. The connection limit comes from the RDS formula with nominal memory.
- **Load test numbers:** time per batch and rows per second are inputs. Replace the sample values with measured ones.
- **Input:** one queue, one function, one RDS for PostgreSQL database, and one insert. Terraform modules are not followed. The firmware header needs the seven names shown in the sample. Files may have 60,000 characters.
- **Tests:** expected numbers for lost, parked and stored readings were worked out by hand and stand in the comments of `SimulatorTest.java`. Others cover the readers, fixes, search, wrong input and simultaneous visitors.
- **Not included:** sign-in, a connection to a real AWS account, and the handler changes some fixes need.
