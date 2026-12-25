# Where is my test result

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://test-results-status-service.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![H2](https://img.shields.io/badge/H2-in_memory-1F4E79)](https://www.h2database.com/)

A testing lab has to tell a patient, a clinic and the billing office where one test stands. Each
needs different facts, and the lab's messages can arrive twice or late. This app keeps one
record per case and shows each of the three its own view.

**Live demo: [test-results-status-service.demo.tanglement.ai](https://test-results-status-service.demo.tanglement.ai)**

The people and cases are invented.

![One case seen by the patient, the clinic and billing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/test-results-status-service/docs/main.webp)

## Try it

The demo's data is shared by its visitors, so your cases may start further along.

1. Press the case button for C-1004. Read what the patient, the clinic and billing each see.
2. Press **Send next stage**. While the case is not yet reported and nobody else is moving it, the reply is 202 and the patient's sentence moves on.
3. Press **Send the same event again**. The reply is 200 with DUPLICATE, and nothing moves.
4. Press **Send an older stage**, then **Send a malformed event**. The first reads STALE, the second gets a 422 reply.
5. Press **Run acceptance checks**, then **Burst: 2,000 events from 8 workers**. The first marks each need as passed or failed; the second reports whether the case ended consistent.

## What it does

| Part | What it does |
|---|---|
| Three views | Shows one case as the patient, the clinic and billing get it |
| Lab events | Sends a next, repeated, older or malformed event and shows the reply |
| Requirements table | Lists five needs with the route for each and a check button |
| Burst | Sends many events to one case from parallel workers |

## Why it is built this way

- **The server picks the fields for each view.** The patient view has a first name and a plain sentence, the clinic view a token and the stage, and billing a test type and a billable flag. The limit: the caller names the role and there is no sign-in.
- **A repeated event is recognised by its id.** The id is the key of the events table, so a second copy of a valid event is answered as a duplicate. The limit: the same news under a new id counts as a new event, and is stale if it is not ahead.
- **A lab event moves a case forward, not back.** One conditional database update raises the stage only when the new one is higher. The limit: an event can skip stages on the way up.
- **Each need has a check that runs.** Five needs are listed with a route, and the button runs a check for each against the running service. The limit: the checks try a few sample cases, not each possible input.

![The requirement checks and their results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/test-results-status-service/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  L[Lab events] -->|POST /api/v1/events| A[Api]
  P[Web page] -->|views and checks| A
  A --> S[StatusService]
  A --> R[Requirements]
  R --> S
  S --> D[(H2: cases, patients, events, reads)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Java 21 |
| Web | Spring Boot 3.3 |
| Database | H2 with plain SQL over JDBC |
| Page | One static HTML file with its own script |
| Build | Gradle |
| Packaging | Dockerfile |

## Run it

You need a Java 21 JDK and Gradle 8.10. From this folder:

```sh
gradle test
gradle bootRun
```

Then open http://localhost:8080.

## Technical details

- **Replies.** 202 applied, 200 duplicate or stale, 404 for a short unknown case id sent with a valid stage and a new event id, and 422 for an event the service judges invalid, such as stage 99.
- **Other routes.** `/api/v1/cases/{id}/events` gives a case's event history and `/api/v1/access-log` counts reads by role. `/health` reports status.
- **Data.** Tables are in `schema.sql`. A restart puts the four starting cases back.
- **Privacy.** Names sit in their own table. With no sign-in, this is a demo of view shaping and not of access control.
- **Tests.** Five tests cover repeats, older stages, bad input, the three views, the checks and a burst.
- **Not included.** Sign-in, a lasting database, a message queue and real lab systems.
