# Exposure Gap Trace Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://exposure-gap-trace-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-437291)
![Spring Boot 3.5](https://img.shields.io/badge/Spring_Boot-3.5-6DB33F?logo=springboot&logoColor=white)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A service member's exposure record has gaps, yet every interface reported success. This desk
follows each sample and lab result from the sender to the record and names the stop that lost it.
It tests a repair first, so no reading lands in the wrong record.

**Live demo: [exposure-gap-trace-desk-demo.tanglement.dev](https://exposure-gap-trace-desk-demo.tanglement.dev)**

All people, sites, IDs and readings are invented.

![Seven of ten records have errors, and the path shows what each stop lost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exposure-gap-trace-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. 7 of 10 people have an exposure record with errors. Click any red ring in the chart: the steps beside it say where that sample was lost.
2. Under **Choose the repair**, pick **Match the last four digits and the birth date**. The four lost lab results come back, but `LAB-7003` now lands on the wrong person, and the replay is blocked.
3. Pick **Compare the count, refuse a short batch**, **Keep the ID as text, 10 characters**, **Map it to** HARBOR7, **Use the day at the site** and **The highest version wins**. The page says that these rules close every gap.
4. Tick **Break the connection halfway** and press **Replay** 8 messages. Four are done. Press **Go on with** 4 messages. All 151 entries are in the right record.
5. Press **Send the finished messages again**. 8 messages are sent and 0 entries change.

## What it does

| Part | What it does |
|---|---|
| Path | Entries that reach each stop: gateway, translator, matching, load |
| Follow a lost sample | Stays, samples and results of each person over time, and one payload stop by stop |
| Choose the repair | Each possible rule with gaps left and entries in a wrong record |
| Replay what was lost | Only the messages that change the record, with a break in the middle |
| Correction note for the release | Rule changes, counts before and after, and message IDs, as text to copy |
| Use your own files | Personnel XML, hygiene samples as JSON, HL7 v2 lab results, sites and crosswalk as CSV |

## Why it is built this way

- **The check does not use the interface code.** `Truth.java` works out from the sent files who should have which entry: full ID, day at the site, highest version, nearest site. Limit: a wrong stay in the personnel file stays wrong.
- **A quick fix is judged by whom it hurts.** Each choice is run over all messages, and an entry in a wrong record blocks the replay. Limit: a mapping is checked by position only if a site lies within 10 km of the sample.
- **A cut batch is found by its count.** The gateway closes the list after 2,400 characters, so what arrives is valid JSON. The sender's count shows the loss. Limit: only the sender can correct a wrong count.
- **A replay can stop and go on.** An entry is replaced as a whole and a lower version never replaces a higher one, so with that rule a second replay changes nothing. Limit: a message is the smallest unit, and the browser keeps the list of finished ones.
- **Person IDs are masked in every trace.** The page shows the first digit, because a lost zero is the thing to see, and the last two. Limit: the source files themselves hold full IDs, and **Use your own files** shows them.

![The replay broke halfway: four messages done, four to go](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exposure-gap-trace-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[XML, JSON, HL7 v2, CSV] --> R[Reader: check each file]
  R --> P[Pipeline: gateway, translator, matching, load]
  R --> T[Truth: what the record should hold]
  P --> C[Trace: compare, name the stop, count each choice]
  T --> C
  C --> U[React page]
  U -->|rules, finished messages| P
```

## Stack

| Layer | Choice |
|---|---|
| Rules, readers, API | Java 21, Spring Boot 3.5 |
| Screen | React 18, TypeScript, Vite |
| Storage | None on the server; the browser tab keeps files, rules and finished messages |
| Tests | JUnit and AssertJ, with hand-worked cases for each rule |

## Run it

Needs Java 21, Gradle 8 and Node 22.

```bash
cd projects/exposure-gap-trace-desk
cd web && npm ci && npm run build && cd ..
mkdir -p src/main/resources/static && cp -r web/dist/. src/main/resources/static/
gradle test
gradle bootRun
```

## Technical details

- **Bad input:** a file that cannot be read is refused with its name, and with the line where that is known. A refused ID is not repeated in the message. XML with a DOCTYPE is refused.
- **Refused replay:** the server answers 409, also if someone calls the address without the page.
- **Area samples:** a sample has a site and no person. It belongs to everyone whose stay covers that day.
- **Limits:** 1.5 MB for all files, 3,000 samples and results, 600 stays, 40 sites, 20,000 links between people and samples under any rule.
- **Accessibility:** states differ by shape as well as colour, the choices are native radio buttons, and a table holds what the chart shows. It had no formal accessibility test.
- **Not included:** a link to a real source system, a message broker, sign-in and roles, and corrections in the source systems.
