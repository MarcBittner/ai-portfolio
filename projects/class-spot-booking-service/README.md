# Class Spot Booking Service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://class-spot-booking-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Kotlin 1.9](https://img.shields.io/badge/Kotlin-1.9-7F52FF?logo=kotlin&logoColor=white)](https://kotlinlang.org/)
[![JVM 21](https://img.shields.io/badge/JVM-21-E76F00)](https://openjdk.org/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![H2](https://img.shields.io/badge/H2-in_memory_SQL-1021FF)](https://www.h2database.com/)

Selling spots in fitness classes goes wrong at busy moments: seven people want the last spot,
a phone sends the same request twice, or the studio's own system stops answering. This booking
service handles each of those, and one page lets you cause them yourself.

**Live demo: [class-spot-booking-demo.tanglement.dev](https://class-spot-booking-demo.tanglement.dev)**

All members, studios and classes are invented.

![Seven requests for one spot: one booked, six on the waitlist](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/class-spot-booking-service/docs/main.webp)

## Try it

1. Press **Reset sample data**. Reformer Pilates is full, with one member waiting.
2. Press the first **Cancel** on that class. The member gets 8 credits back, and the waiting member is booked in their place.
3. Press **Retry a booking 3 times**. Three identical requests make one booking and one charge.
4. Press **Rush for the last spot**. Seven members ask for one yoga spot at the same moment. One is booked and six join the waitlist.
5. Press **Take studio system down**, then **Cancel** the booking on Spin 45. It is a late cancel, so no credits come back. A few seconds later a warning says the studio sync is behind. Press **Bring studio system back**: the warning clears and the studio gets the update.

## What it does

| Part | What it does |
|---|---|
| Classes | Spots taken, who is booked or waiting, and buttons to book, join the waitlist or cancel |
| Stress tests | The rush for one spot, and the same request sent three times |
| Service health | Requests, refusals, errors, the 95th percentile time, and a warning when something is wrong |
| Studio system sync | Whether the studio's system is up, and the updates it has received |
| Member credits | What each member has left |

## Why it is built this way

- **A class cannot be oversold.** Each change locks the class row first, so requests for one class are decided one at a time. A database rule also refuses more bookings than spots.
- **A retry does not charge twice.** The request's `Idempotency-Key` is saved in the same transaction as the booking. A repeat makes no second booking or charge. It returns the same booking with its status now, which may have changed since the first answer. A key used for a different request is refused.
- **Money and spots move together.** Credits, the spot and the waitlist change in one transaction. A waiting member who cannot pay is skipped, and the next one is booked.
- **An outage delays updates, not bookings.** The update for the studio is stored with the booking and sent afterwards. If the studio is down, it is tried again until it arrives. A restart or **Reset sample data** drops updates that are still waiting.

![The studio system is down, one update is waiting, and the page warns about it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/class-spot-booking-service/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Spring Boot API]
  A --> S[Booking service]
  S -->|one transaction| D[(H2: classes, credits, keys, outbox)]
  D --> O[Sender, twice a second]
  O -->|retries until it works| P[Simulated studio system]
  A --> M[Request times and errors] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Kotlin 1.9 on JVM 21, Spring Boot 3.3 |
| Data | H2 held in memory, with hand-written SQL through JdbcTemplate |
| Page | One HTML file with its script inline |
| Tests | JUnit, against the running service |

## Run it

Needs Java 21 and Gradle 8.10. Run from this folder.

```bash
gradle test
gradle bootRun   # http://localhost:8080
```

## Technical details

- **API:** `POST /api/bookings` answers 201 for a new booking and 200 for a repeat. `DELETE /api/bookings/{id}` cancels. `GET /api/state` and `GET /health` read. A refused booking or cancellation carries a `code`, such as `KEY_REUSED`. A body or id that cannot be read gets a 400 without one.
- **Late cancels:** less than 12 hours before the class, no credits are returned.
- **Retries to the studio:** the wait grows from 2 to 8 seconds. The list of waiting updates is in memory, so it does not survive a stop.
- **Tracing:** each booking request gets an `X-Request-Id` and a log line. The health numbers cover the last 200 of them.
- **Data:** H2 runs in PostgreSQL mode. All visitors share the data, and **Reset sample data** or a restart brings it back. No personal data is asked for.
- **Tests:** seven requests at once for one spot, one key sent five times in parallel, refunds, the waitlist, late cancels, error codes, and recovery after a studio outage.
- **Not included:** sign-in, payments, a real studio system, and lasting storage.
