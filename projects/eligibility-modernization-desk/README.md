# Veteran eligibility cutover desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://eligibility-modernization-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-ED8B00)
![Spring Boot](https://img.shields.io/badge/Spring_Boot-6DB33F)
![React 19](https://img.shields.io/badge/React-19-61DAFB)
![H2](https://img.shields.io/badge/H2-in_memory-1021FF)

A team is moving veteran health care eligibility decisions out of an old system into a new
service. If the two disagree, a veteran could land in the wrong priority group. This desk runs
each application through both, explains the differences, and holds back the switch until they are settled.

**Live demo: [eligibility-modernization-desk.demo.tanglement.ai](https://eligibility-modernization-desk.demo.tanglement.ai)**

The applications are invented and the rules are simplified. Visitors share one set of data.

![The cutover panel with open differences](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eligibility-modernization-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Open differences** shows 3.
2. Press **Route decisions to new service**. It is refused because differences are still open.
3. Press **Correct the new service** on both cards that have it. On the third card fill in **Why the legacy result is wrong** and press **Keep new behaviour**.
4. Press **Route decisions to new service**. **Live decisions** changes to New service.
5. Press **Take records system down**, then **Submit application**. The event shows Retrying, then Parked for replay. Press **Bring records system back**, then **Replay parked events**. It shows Delivered.

## What it does

| Part | What it does |
|---|---|
| Cutover | Counts applications replayed, matching results and open differences, and switches or rolls back live decisions |
| Differences to resolve | A card for each rule where the engines have disagreed, with its policy. An open card also names examples |
| New application and enrollment events | Decides a new application with the live engine and shows the delivery of its event |
| Both engines table | The old result, the new result and the new service's reason for each application |

## Why it is built this way

- **The old rules stay as the baseline.** The new service calls them over SOAP, and resolving a difference changes only the new rules or records a reason. The old rules here are a stand-in written inside the same program.
- **The server holds back the cutover.** A switch request that finds a difference open is refused. It checks only the applications loaded at that moment.
- **A resolution has to match the written policy.** Where the policy says the new service is wrong, you must correct it. Where the old result is wrong, you keep the new one and give a reason. Its wording is not judged.
- **The application and its event are saved in one transaction.** A records system outage holds up delivery: an event that fails three tries is parked, and **Replay parked events** starts it on a new round. The database is in memory, so a restart loses both.
- **Rollback is a button, not a release.** Which engine decides is a stored setting. Rolling back does not change decisions already made.

![A parked enrollment event waiting for replay](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eligibility-modernization-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] --> A[Spring Boot REST API]
  A --> N[New rules]
  A -->|SOAP| O[Old rules stand-in]
  A --> D[(H2 database)]
  S[Scheduled delivery] --> D
  S --> R[Records system switch, simulated]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Java 21, Spring Boot, Spring Data JPA, Maven |
| Old system interface | SOAP 1.1 endpoint at `/legacy/eligibility` |
| Database | H2 in memory |
| Web | React 19 and TypeScript, built with Vite |
| API documentation | OpenAPI, with Swagger UI at `/swagger-ui/index.html` |
| Tests | JUnit for the rules and gates, Vitest for the screen wording |

## Run it

You need Java 21, Maven and Node.

```sh
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/eligibility-modernization-desk/web
npm ci
npm test
npm run build -- --outDir ../src/main/resources/static
cd ..
mvn verify
mvn spring-boot:run
```

Then open http://localhost:8080.

## Technical details

**The rules.** An application holds a disability rating, a few yes or no facts, years since combat, household income and dependents. The result is a priority group or "not eligible". The three planted differences are a rating of exactly 50%, a combat window of five years where policy says ten, and an income limit that should rise with dependents.

**Limits.** The web service refuses a rating of 101, 16 dependents or an income of 1,000,001, and limits the length of a name and a reason. The SOAP endpoint does not apply these limits. Applications sent one at a time are refused once the sample holds 60, and the events table shows the latest eight.

**Safety.** There is no sign-in, so do not enter real details. The SOAP reader refuses a document type declaration, which blocks a common XML attack.

**Tests.** JUnit covers the 50% boundary, the SOAP round trip, the cutover gate and the event's park and replay. `mvn verify` runs them.

**Not included.** Sign-in, a message broker, a real records system, a permanent database and an accessibility audit.
