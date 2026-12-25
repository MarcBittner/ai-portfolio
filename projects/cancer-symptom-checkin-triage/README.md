# Cancer Symptom Check-in and Triage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cancer-symptom-checkin-triage-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![MySQL](https://img.shields.io/badge/MySQL-4479A1?logo=mysql&logoColor=white)](https://www.mysql.com/)

People on cancer treatment can turn seriously ill at home between visits. Here a patient
sends a short symptom check-in, the clinic nurse sees the urgent ones first, and a family
caregiver sees the parts the patient chooses to share.

**Live demo: [cancer-symptom-checkin-triage-demo.tanglement.dev](https://cancer-symptom-checkin-triage-demo.tanglement.dev)**

All people, clinics and readings are invented. The triage rules are examples, not medical advice.

![Nurse worklist with an overdue red check-in above amber ones](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cancer-symptom-checkin-triage/docs/main.webp)

## Try it

The demo is shared, so another visitor can change it while you look.

1. Press **Reset demo data**. On **Nurse worklist**, find the top red card, marked **Overdue since**. Press **Mark reviewed** with the note empty, and it asks what was done.
2. Open **Patient check-in**. Set **Temperature (C)** to 38.2 and press **Send check-in**. A red card says to call the oncology helpline now.
3. On the same screen, clear **Share my latest symptoms**, then open **Caregiver**. It reads "Symptoms are not shared with you."
4. Open **US data access**. With **Engineer on the UK team** selected, press **Open record**. It is refused, and the refusal appears in the **Access log**.
5. Under **Working as** choose **Engineer in US hours** and press **Write handover note**. The note gives a patient reference and timings, with no name or reading.

## Screens

| Screen | What it does |
|---|---|
| Nurse worklist | Unreviewed check-ins from the nurse's region, red first, with the reasons and, on red and amber ones, a review deadline |
| Patient check-in | Form for temperature and symptoms, sharing switches and recent history |
| Caregiver | The triage level and reasons from the latest stored check-in, and the next appointment, if the patient shares them |
| US data access | Opens a record as a nurse or engineer, writes a handover note and shows the access log |

## Why it is built this way

- **Triage is a short function, not a model.** A temperature that rounds to 38.0 C or more, a severe symptom or moderate breathlessness makes a check-in red, and the card names the reason. Limit: it knows only the symptoms on the form.
- **Opening a record as staff is checked on the server.** In these staff requests, US records open only for staff located in the US, and a nurse opens only records from their own region. Open record, review and handover log the access answer, yes or no, for a known staff member and patient. Limit: there is no login, so the visitor picks who they are. Only the worklist, open record, review and handover requests name a staff member, so the caregiver view has no such check. The worklist writes no log entry, and a refused review can still show as allowed in the log.
- **A handover note is written without a name, symptom or reading.** It holds the writer and their location, a record reference with the patient's region, the triage level and timings. Limit: a nurse's note carries the nurse's name, the level is health information, and a reference can identify someone to a person who knows the case.
- **Sharing is applied to the caregiver answer on the server.** An unshared part comes back empty. Limit: the server does not check that the caller is that caregiver.

![US data access with a handover note and the access log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cancer-symptom-checkin-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[React screens] -->|GraphQL| API[Node server]
  API --> R[Triage and access rules]
  API --> DB[(MySQL: patients, check-ins, access log)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript on server and client |
| Front end | React 18, built with Vite |
| API | GraphQL with graphql-js on Node's HTTP server |
| Database | MySQL through mysql2 |
| Tests | Node's test runner, run with tsx |

## Run it

Run here on Node 22. It needs a MySQL database you can wipe: starting the app empties its tables. Put your own user, password and database in the address, then open port 8080. The last setting in that address is for a local server without TLS only.

```bash
export DATABASE_URL="mysql://user:password@127.0.0.1:3306/checkins?allowPublicKeyRetrieval=true"
npm ci
npm test
npm run build
npm start
```

## Technical details

- **Data model:** tables for patients, check-ins and the access log in `src/server/mysql.ts`, with a foreign key from check-ins to patients.
- **Deadlines:** one hour for red and 24 hours for amber, as invented demo targets. A review made after the deadline still counts as missed.
- **Amber rules:** a temperature that rounds to 37.5 C or more, a moderate symptom other than breathlessness, or one that got worse since the last check-in.
- **Request limits:** one top-level GraphQL field per request, small request bodies and a length limit of 300 on review notes. Old check-ins and log lines are dropped.
- **Image:** the `Dockerfile` builds on MySQL 8.4 and starts its own database.
- **Tests:** triage thresholds and input ranges, one field per request, new check-ins, worklist order, access refusal and logging, handover contents, review rules and caregiver sharing. They use an in-memory store unless `TEST_DATABASE_URL` names a database.
- **Not included:** sign-in, a mobile app, links to hospital record systems, notifications, encryption at rest and any compliance assessment.
