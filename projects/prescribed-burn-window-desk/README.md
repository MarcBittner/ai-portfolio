# Prescribed burn window desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://prescribed-burn-window-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Material UI](https://img.shields.io/badge/Material_UI-007FFF?logo=mui&logoColor=white)](https://mui.com/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![SQL Server](https://img.shields.io/badge/SQL_Server-CC2927)](https://www.microsoft.com/sql-server)

A fire crew may light a planned burn when the weather is inside limits written for that piece of
ground, and when the smoke will not drift onto people. This app checks each burn unit against both,
takes an ignition request to a fire management officer, and records the decision.

**Live demo: https://prescribed-burn-window-desk-demo.tanglement.dev**

All burn units, sites and sample forecasts are invented.

![Map of burn units and sensitive sites beside a table of weather window results, with one unit opened below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prescribed-burn-window-desk/docs/desk.webp)

## Try it

1. Press **Aspen Draw**. The four weather checks pass, and a warning says smoke would drift toward Pine Valley School.
2. Press **Request ignition**. The request column reads **Waiting for approval**.
3. Set **Your role** to **Fire management officer** and press **Approve ignition**. It is refused until you record a mitigation. Type one in **Smoke mitigation or reason** and approve again. The **Decision log** shows both steps.
4. Set **Burn day** to the third date. All six units read **Out of prescription**.
5. Back on the first date, press **Compare with the live National Weather Service forecast** to see the same checks on today's real hourly forecast. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Map | Burn units coloured by result and smoke-sensitive sites, drawn with the ArcGIS Maps SDK |
| Burn units table | Acres, result and request status for the chosen day |
| Unit detail | Forecast against the prescription for temperature, humidity, wind speed and wind direction |
| Request and approval | The burn boss asks, the officer approves or returns with a note |
| Decision log | Who did what, newest first |

## Why it is built this way

- **The server decides the result.** The REST API evaluates the prescription and refuses a request for a unit that is out, whatever the screen shows. It judges the forecast stored with the request, so a later change in the weather is not picked up.
- **Smoke is a separate answer from weather.** A unit can pass the four checks and still send smoke downwind to a site within 5 miles. That is a straight-line wind rule, not a smoke dispersion model.
- **The database blocks duplicates.** A filtered unique index allows one open request for a unit and day per visitor. It does not stop two units that share crews from being approved together.
- **A decision is taken once.** The update applies to a pending request, so a second decision gets an error. The demo has no way to revoke an approval short of a reset.
- **The map is not the only way in.** The table carries the same results as text, and a browser test runs an accessibility scan at phone width. The scan skips the map itself.

## Architecture

```mermaid
flowchart LR
  UI[React and Material UI] -->|REST| API[Node and Express]
  UI --> MAP[ArcGIS Maps SDK] --> OSM[OpenStreetMap tiles]
  API --> RULES[Prescription and smoke rules]
  API --> DB[(SQL Server or SQLite)]
  API -->|on request| NWS[National Weather Service API]
```

## Stack

| Layer | Choice |
|---|---|
| Screens | React 18, TypeScript, Material UI, built with Vite |
| Map | ArcGIS Maps SDK for JavaScript 4.32 from its public CDN, on an OpenStreetMap basemap |
| API | Node, Express |
| Database | Microsoft SQL Server when `SQLSERVER_URL` is set, else SQLite. The live copy uses SQLite |
| Tests | Vitest for the rules and the API, Playwright with axe for the screens |
| Delivery | Docker image with a health check |

## Run it

Needs Node 22.13 or later.

```bash
npm ci
npm run build
npm start                 # http://localhost:8080
npx playwright install chromium
npm test
```

To run on SQL Server, set `SQLSERVER_URL` to a connection string such as
`Server=localhost,1433;Database=burns;User Id=sa;Password=...;Encrypt=true;TrustServerCertificate=true`.
The database must exist; the app creates its two tables. `npm run test:unit` then runs the API tests against it.

## Technical details

- **Data:** six units, four sensitive sites and a fixed seven-day sample forecast that starts today, in Mountain Time.
- **Roles:** the role switch sends a header. It shows what each role may do and is not a sign-in.
- **Visitors:** each browser gets a random id, so your requests stay separate from other people's. Rows older than a day are removed.
- **Live forecast:** the 1 pm hour from api.weather.gov (the next hour once 1 pm has passed), cached for ten minutes. It is shown for comparison and is not used for approval. A slow or failed reply shows a message and leaves the sample forecast in place.
- **Queries:** the same parameterised SQL runs on both databases; the schema is written once for each.
- **Not included:** fuel moisture, spot weather forecasts, crew and equipment assignment, ArcGIS Online layers and real sign-in.
