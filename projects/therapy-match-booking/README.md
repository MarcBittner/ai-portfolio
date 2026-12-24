# Therapy Match and Booking

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://therapy-match-booking-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)

Someone looking for online therapy wants to know two things first: what it will cost, and who
is allowed to treat them. This app checks their insurance, shows therapists licensed in their
state, and books a first session, even while the insurer's system is down.

**Live demo: [therapy-match-booking-demo.tanglement.dev](https://therapy-match-booking-demo.tanglement.dev)**

All members, therapists, insurers and plans are invented.

![Coverage checked, with matching therapists and the times they are free](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/therapy-match-booking/docs/main.webp)

## Try it

1. Press **Maya, New York**, tick **Simulate insurer outage** and press **Check coverage**. After three tries the page says "Coverage pending" and that you can book now.
2. Keep **Anxiety** selected and press **Find therapists**. You see who matches and why, and how many are hidden because they are not licensed in New York.
3. Press one of the times. **Session booked** appears.
4. Press **Send the same request again**. The server answers with the same booking number and makes no second session.
5. Press **Care team view**. The three failed calls to the insurer are listed. Press **Re-check coverage**, and the booking shows a $25 copay.

## Screens

| Screen | What it does |
|---|---|
| Member booking | Checks coverage, asks for topic, time and language, lists therapists with reasons, and books a time |
| Care team view | Lists the booked sessions with their coverage, re-checks pending ones, and shows the recent calls to the insurer |

## Why it is built this way

- **A license is a condition, not a bonus point.** Therapists without a license for the state are taken out before ranking, and the server checks again at booking. The limit: the app believes the state the member picks.
- **An insurer outage does not stop a booking.** The check tries three times with a one second limit each, then marks the coverage as pending and lets the person go on. The limit: nobody is told the price until a person presses the re-check button.
- **The same request twice makes one booking.** Each booking carries a key. A repeat with the same key gets the first booking back, and the same key with another time is refused. The limit: the server remembers about 500 keys, and forgets them on a restart.
- **The insurer's format stays in one file.** `server/eligibility.js` turns the answer into verified, not covered or unknown member, and three failed tries into pending. Apart from the stand-in insurer, the rest of the app does not read its field names. The limit: it knows one format, that of the stand-in insurer.

![The care team view with a pending booking and three failed insurer calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/therapy-match-booking/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] -->|JSON| A[Express server]
  A --> M[Matching: license first, then rank]
  A --> E[Coverage check, three tries]
  E -->|HTTP| I[Stand-in insurer, same app]
  A --> S[(Bookings and keys in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | JavaScript, React 18, built with Vite |
| Server | Express on Node 20 or newer |
| Data | In memory |
| Matching | The code in `server/matching.js`, with no AI model |
| Tests | Node's test runner |

## Run it

Needs Node 20 or newer.

```bash
npm ci
node --test tests/*
npm run build   # builds the page
npm start       # http://localhost:8080
```

The tests are started directly because `npm test` hands Node a folder. That works on Node 20, but current Node 22 refuses it.

## Technical details

- **Ranking:** ten points for each shared topic, five if the preferred time is free or no time is preferred, minus the days until the therapist's first working day, even when that day is fully booked. Language is a condition, like the license.
- **Insurer errors:** timeouts and server errors are tried again. "No such member" is a definite answer and is not.
- **A taken time:** the server answers 409, and the time leaves the list.
- **API:** described at `/api/openapi.json`. Input errors name the field.
- **Privacy:** there is no login, and visitors share the bookings. The care team view is open to them too, so do not enter a real member number. **Reset demo data** clears it for everyone.
- **Times:** shown in Eastern time for each therapist, including those in Texas and California.
- **Tests:** ten tests cover licensing, language, the times shown, the insurer's format, retries, timeouts, repeated requests, taken times and input errors. The order of the ranking is not tested.
- **Not included:** a database, sign-in, payment, video, a way to cancel, and a real insurer.

The reasons behind the design, with the cost of each, are in `docs/design.md`.
