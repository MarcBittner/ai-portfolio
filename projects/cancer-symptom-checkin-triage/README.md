# Cancer Symptom Check-in and Triage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cancer-symptom-checkin-triage-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![MySQL](https://img.shields.io/badge/MySQL-8.4-4479A1?logo=mysql&logoColor=white)](https://www.mysql.com/)

People on cancer treatment can turn seriously ill at home between visits. Here a patient sends a
short symptom check-in, the clinic nurse sees the urgent ones first, and a family caregiver sees
the parts the patient chooses to share.

**Live demo: [cancer-symptom-checkin-triage-demo.tanglement.dev](https://cancer-symptom-checkin-triage-demo.tanglement.dev)**

All people, clinics and readings are invented. The triage rules are examples, not medical advice.

![Nurse worklist with one overdue red check-in above two amber ones](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cancer-symptom-checkin-triage/docs/worklist.webp)

## Try it

1. On **Nurse worklist**, look at Maria Ellison's red card, marked **Overdue since**. Press **Mark reviewed** with the note empty. It asks what was done.
2. Open **Patient check-in**. Set **Temperature (C)** to 38.2 and press **Send check-in**. A red card says to call the oncology helpline now.
3. On the same screen, clear **Share my latest symptoms**, then open **Caregiver**. It now reads "Symptoms are not shared with you."
4. Open **US data access**. With **Engineer on the UK team** selected, press **Open record**. It is refused, and the refusal appears in the **Access log**.
5. Switch **Working as** to **Engineer in US hours** and press **Write handover note**. The note gives a patient reference and timings, with no name or reading.

**Reset demo data** at the top puts the starting records back.

## Screens

| Screen | What it does |
|---|---|
| Nurse worklist | Lists open check-ins of the nurse's own clinic, red first, with the rule that fired and the review deadline |
| Patient check-in | Phone-width form for temperature and seven symptoms, sharing switches and recent history |
| Caregiver | Shows the latest symptoms and next appointment if the patient shares them |
| US data access | Opens a record as a nurse or engineer, writes a handover note, shows the access log |

## Why it is built this way

- **Triage is a short function, not a model.** A temperature of 38.0 C, a severe symptom or moderate breathlessness makes a check-in red, and the card names the reason. It stops being enough for a symptom or treatment the seven questions do not cover.
- **The US access rule runs in the API, not in the browser.** For staff requests the server checks location and role before it returns a record. Its limit: the demo has no login, so the visitor picks who they are, and the patient and caregiver queries are open.
- **A handover note is built without patient details.** It is made from the record's reference, level and timings, so it can go to colleagues abroad. A reference plus a time can still identify someone to a person who already knows the case.
- **Sharing is applied to the caregiver answer on the server.** An unshared part comes back empty rather than being hidden on screen. The demo does not check that the caller is that caregiver.

![US data access with a handover note and the access log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cancer-symptom-checkin-triage/docs/us-access.webp)

## Architecture

```mermaid
flowchart LR
  UI[React screens] -->|GraphQL| API[Node server]
  API --> Rules[triage and access rules]
  API --> DB[(MySQL: patients, checkins, audit)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript on server and client |
| Front end | React 18, built with Vite |
| API | GraphQL with graphql-js on Node's HTTP server |
| Database | MySQL 8.4 through mysql2 |
| Tests | Node's test runner, run with tsx |

## Run it

Needs Docker. Then open http://localhost:8080.

```bash
docker build -t checkin .
docker run --rm -p 8080:8080 checkin
```

Tests need Node 18 or later: `npm ci && npm test`. Set `TEST_DATABASE_URL` to a MySQL database you
can wipe to run the API tests against it instead of the in-memory store.

## Technical details

- **Data model:** three tables in `src/server/mysql.ts`: patients, check-ins and the access log, with a foreign key from check-ins to patients and an index on patient and time.
- **Deadlines:** one hour for red and 24 hours for amber. These are invented demo targets. A review made after the deadline is reported as missed in the handover note.
- **Trend rule:** a symptom that is one grade or more above the previous check-in turns the result amber.
- **Public demo limits:** one GraphQL field per request, small request bodies, notes up to 300 characters, and the oldest rows are dropped past 300 check-ins or log lines. All visitors share one database, so another visitor's changes can show up.
- **Tests:** triage thresholds and input ranges, access refusal and logging, handover contents, review rules and caregiver sharing.
- **Not included:** sign-in, a native or hybrid mobile app, links to hospital record systems, notifications, encryption at rest, and any compliance assessment.
