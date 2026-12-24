# Field Outage Design Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://field-outage-design-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-437291)](https://openjdk.org/projects/jdk/21/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A connected product can run well with a few hundred pilot devices and lose data at launch, the first day something is down. This app is for the lead who signs off the design. It reads the device settings, Terraform and SQL, plays a normal day and two outages at launch size, and finds the cheapest fixes that keep the readings.

**Live demo: [field-outage-design-review-demo.tanglement.dev](https://field-outage-design-review-demo.tanglement.dev)**

All products, fleets and costs are invented.

![The verdict and the path of a reading](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-outage-design-review/docs/screenshot.png)

## Try it

1. Open **Cold-room probes**. The verdict is "Do not launch 40,000 devices on this design". Four of the five steps from device to table show **Breaks**, each with its file and line.
2. Under **What to change**, tick **Open the gateway to the account limit**. The backlog now reaches the database: **Function to database** turns from **Holds** to **Breaks**.
3. Press **Find the cheapest fixes that pass**. Five fixes for 7.5 days of work make it "Ready for 40,000 devices". Each chosen row says what fails without it.
4. Set **Launch fleet** to 60000 and press the button again. **Spread the fleet over the interval** joins the list: even an open gateway cannot take that many devices in one second.
5. Set **Launch fleet** back to 40000, tick **Firmware is frozen** and press the button once more. No set of the allowed fixes survives a 45-minute outage. The app offers the longest one that holds, 26 minutes.

## What it does

| Part | What it does |
|---|---|
| The path of a reading | Compares what the design has at five steps with what it has to handle |
| Three drills at launch size | Normal day, cloud unreachable, database down: readings waiting, lost and parked over time, and the largest fleet that passes |
| What to change | Eleven fixes with editable costs, ticked by hand or found by search |
| What breaks, and where | Each problem with its sum, file and line |
| The files under review | Edit or paste them, see the patch, download a decision record |

## Why it is built this way

- **It reads the files, not a form.** The app follows the event source mapping to queue, function and database. Fleet, outages and load test numbers are typed in.
- **It asks instead of guessing.** A setting on this path that it cannot read stops the review with the file and line. A missing one takes the AWS default, and the page lists it. Other Terraform is not checked.
- **Fixing one step moves the failure.** So each set of fixes is written into the text, read back and played again, unless a plain sum already rules it out. A fix comes in one size, such as 25 readings to a request.
- **The advice is a search.** Sets are tried in order of first-year cost, and the first that passes wins. It is the cheapest of these eleven fixes only. After 20 seconds the search stops and says so.
- **Repeats are checked in the SQL.** A key counts when it is made of values the device sends and the insert uses it. The app knows the device column by its name, such as `device_id`.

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
| Service | Java 21 and the JDK's own HTTP server |
| Page | TypeScript, React 18, Vite |
| Tests | A small Java test runner in `src/test`, and Vitest |
| Build | Gradle, npm, one Docker image |

## Run it

Needs Docker.

```bash
docker build -t field-outage-design-review .
docker run -p 8080:8080 field-outage-design-review
```

Or with Java 21, Gradle 8 and Node 22:

```bash
cd web
npm ci
npm run build
npm test
cd ..
gradle test
gradle run
```

Both serve http://localhost:8080.

## Technical details

- **Privacy:** the server stores no file. Your work stays in your browser, so visitors cannot change each other's and a restart loses nothing. **Reset sample data** clears it.
- **Simulation:** one step is one second. A sample of 1,000 to 4,000 devices stands for a larger fleet. It models back-off, jitter, buffer, gateway limits, attempts, visibility timeout, in-flight limit, worker growth, connections and row rate.
- **Simplified:** batches count as full, a refused call takes as long as a good one, and the AWS slowdown for a failing event source is left out. Connection limits use nominal memory.
- **Input:** one HTTP API, queue, function, RDS for PostgreSQL database and insert. REST APIs, limits on a single route, dynamic blocks and Terraform modules are not read. A file may have 60,000 characters.
- **Tests:** expected numbers for lost, parked and stored readings were worked out by hand, with the sums in `SimulatorTest.java`.
- **Not included:** sign-in, a connection to a real AWS account, and the handler changes some fixes need.
