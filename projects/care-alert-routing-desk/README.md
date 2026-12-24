# Care alert routing desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://care-alert-routing-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-E76F00)
![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F)
![React 18](https://img.shields.io/badge/React-18-61DAFB)
![H2](https://img.shields.io/badge/H2-in_memory-1F4E79)

When a patient turns up in an emergency room, is admitted or goes home, the people looking
after them need to hear about it. This app reads the hospital's message, finds the patient,
gives a care team member a follow-up time, and holds some problem cases for a person to fix.

**Live demo: [care-alert-routing-desk.demo.tanglement.ai](https://care-alert-routing-desk.demo.tanglement.ai)**

All patients, staff and hospitals are invented.

![Care team inbox with follow-up times, a held message and the sample event buttons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-alert-routing-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Emergency discharge**, then **Send message**. A notice says the alert was routed to Sam Ortiz. A panel on the right lists the steps the message went through.
2. Press **Send message** again. The notice says it was already received, and **Repeats ignored** goes to 1.
3. Press **Unknown facility code**, then **Send message**. A card for code LKVW appears under **Held messages**. In the field labelled "Facility name for LKVW", type a name and press **Register and replay**. The alert is routed to Priya Raman.
4. Press **Two patients, one name**, then **Send message**. Under **Which patient is this?** pick MARIA GARCIA, MRN1007 and press **Confirm patient and route**. This patient has a behavioural health flag, so the alert goes to Dr. Lena Brooks.
5. In the **Care team inbox** row for MRN1007, press **Acknowledge**, then **Mark contacted**.

## What it does

| Part | What it does |
|---|---|
| Messages received | Sits in a row of counts with open alerts, held messages, repeats and messages needing no follow-up |
| Send a hospital event | Fills the box with a sample message, or takes one you paste |
| Care team inbox | Lists alerts with the rule, the assignee and a due label, which can be wrong outside UTC |
| Held messages | Asks for a facility name or a patient choice, then processes the message again |
| What happened to message | Shows the steps and the stored text of one message |

## Why it is built this way

- **A held message is routed again from its stored text.** An accepted new message is stored with outer whitespace trimmed. Registering a facility replays the messages held for that code. A message the parser refuses is not saved.
- **A resent message does not make a second alert.** A repeat is recognised by facility code and message control id, backed by a unique constraint. The limit: a different event that reuses the same pair is ignored too.
- **Two patients with one name and birth date wait for a person.** If the record number and birth date match nobody, the app tries name and birth date, and two matches put the message on hold. The limit: a match on record number and birth date does not check the name.
- **Urgency and follow-up time come from fixed rules.** `Rules.java` picks 2, 12, 24 or 48 hours from event type, patient class and, for emergency discharges, earlier alerts, counted from the message time. The inbox shows the rule's wording. Who gets the alert is decided in `Desk.java`: the behavioural health lead for flagged patients, otherwise their care manager.

![A held message with two patients who share a name, waiting for a choice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-alert-routing-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: React page] -->|JSON and HL7 text| A[Spring Boot API]
  A --> D[Desk service]
  D --> P[HL7 parser]
  D --> R[Routing rules]
  D -->|JdbcTemplate| H[(H2 in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Java 21, Spring Boot 3.3 |
| Data | H2 in PostgreSQL mode, held in memory, queried with `JdbcTemplate` |
| Page | React 18 and TypeScript, bundled with esbuild and served by the same app |
| Tests | JUnit through `spring-boot-starter-test` |

## Run it

Needs Node 22, JDK 21 and Gradle 8. Run this from `projects/care-alert-routing-desk`, then open http://localhost:8080. `gradle test` runs the tests.

```bash
cd web
npm ci
npm run build
cd ..
mkdir -p src/main/resources/static
cp web/index.html web/app.css web/dist/app.js src/main/resources/static/
gradle bootRun
```

## Technical details

- **Input:** `POST /api/messages` takes an HL7 v2 ADT message as plain text, up to 4000 characters. The parser reads the MSH, PID and PV1 segments. The message time is read as yyyyMMddHHmm.
- **What gets an alert:** emergency arrival, inpatient admission and both kinds of discharge. Other events are recorded without an alert, and so are patients not on the roster.
- **Alert states:** open, then acknowledged, then contacted. The server rejects a skipped step.
- **Limits:** the demo holds 300 messages, then asks for a reset. A very long patient class or event type returns a server error. Copies of one message sent in parallel can return a server error.
- **Data:** the database is in memory. It is reseeded on restart or with **Reset sample data**, and visitors share it.
- **Tests:** they cover parsing, rules, repeats, facility replay, the patient choice, state order and a refused message.
- **Not included:** sign-in, a message queue, a full HL7 parser, a persistent database. Do not paste real patient data.
