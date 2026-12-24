# Genetic Test Status Portal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://genetic-test-status-portal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-orange)
![Spring Boot 3.3.5](https://img.shields.io/badge/Spring_Boot-3.3.5-6DB33F?logo=springboot&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

People who wait for a genetic test want to know where the sample is and what to do next. This
app shows them one status and one next step, and gives the care team the lab events behind it.
It handles rejected tubes, repeated events and events that arrive late.

**Live demo: [genetic-test-status-portal-demo.tanglement.dev](https://genetic-test-status-portal-demo.tanglement.dev)**

The patients, clinics and lab events are invented. This is not medical advice.

![The patient view asking for a new blood sample, with three times to pick from](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/genetic-test-status-portal/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Patient view** opens on a patient whose tube the lab could not use. Pick a time and press **Book blood draw**. The page confirms the time, and the patient's tile changes to "Redraw booked".
2. Open **Care team view** and press **Send late results for the old tube**. The answer is "Results released: Out of date, ignored", and the order stays on tube 2 at "Collection kit sent".
3. Press the first button, which reads Send "Sample received". The order moves on. Now press **Send the same event again**. The answer is "Sample received: Duplicate, ignored".
4. Read **Messages to the patient** and **Who opened this record**. The message says only that there is an update. The list shows each time you opened this record.
5. Go back to **Patient view** and choose the tile marked "Counseling not booked". Pick a time and press **Book counselor call**. The tile changes to "Counseling booked".

## Screens

| Screen | What it does |
|---|---|
| Patient view | One headline, the next step, times to book, the expected date window and the five stages |
| Care team view | Buttons that send lab events, the event history, the messages and the access list |

## Why it is built this way

- **A repeated lab event changes nothing.** The event id is the primary key of the event table and is checked first. Event ids must be unique across orders. When six copies of one event were sent at the same moment, one was applied. Some of the others got a server error, not the answer "duplicate".
- **News about an old tube is ignored.** Each event names its tube, and a rejected sample raises the tube number. An event for the wrong tube is stored as out of date and moves nothing.
- **Late events do not move an order back.** A stage can only go forward, except when the lab rejects a sample. An event may skip a stage. If results arrive while a new blood draw is still needed, the patient keeps seeing the request for a new sample.
- **Messages carry no health detail.** The text is one fixed sentence that asks the patient to sign in. In this demo a timer marks it as sent, and no text or email leaves the service.
- **Opening a record leaves a trace.** The server logs the read when it builds either view. The row of patient tiles, with names and stages, is not logged. The care team view shows the latest 8 entries.

![The care team view after a late event and a repeated event were both ignored](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/genetic-test-status-portal/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page: patient and care team views] -->|JSON| C[ApiController]
  C --> S[PortalService, one transaction per call]
  S --> D[(PostgreSQL: orders, events, messages, access log)]
  O[Outbox timer] -->|marks messages sent| D
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Sass, Vite 6 |
| Service | Java 21, Spring Boot 3.3.5, Spring Data JPA |
| Data | PostgreSQL |
| Tests | JUnit against a real PostgreSQL, Vitest for the page's wording rules |

## Run it

Needs JDK 21, Gradle, Node 22 and a PostgreSQL server. Use an empty database, because the service creates its tables again at each start. Replace `user` and `password` with your own.

```bash
cd projects/genetic-test-status-portal
createdb portal
DATABASE_URL=postgres://user:password@localhost:5432/portal gradle bootRun
```

In a second terminal, start the page and open the address it prints:

```bash
cd projects/genetic-test-status-portal/web
npm ci
npm run dev
```

For the tests, stop the service and run this from the project folder:

```bash
cd projects/genetic-test-status-portal
DATABASE_URL=postgres://user:password@localhost:5432/portal gradle test
cd web && npm test
```

## Technical details

- **Privacy:** there is no sign-in. A visitor can switch between both views and open each sample patient. A real portal would need accounts and roles before it held real records.
- **Data:** four sample orders, written again at each start and by the reset button. Reset also empties the access log. Visitors to the live demo share the same orders.
- **Booking:** the server accepts only a time it offered, and one booking per need. Offered times skip weekends and a short list of holidays.
- **Dates:** the expected window starts at 8 to 11 days from the reset, and is set again when the lab receives a sample.
- **Tests:** they cover repeated, late and old-tube events, booking, the message text and the access log.
- **Not included:** the test results themselves, a real lab connection, and real text or email delivery.
