# Sleep clinic patient diary and clinician queue

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sleep-clinic-patient-portal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

People working on poor sleep need to know what to change this week, and their clinic needs to know
whom to look at first. This app lets a patient keep a sleep diary and get a weekly recommendation,
and gives a clinician a queue of patients to open.

**Live demo: [sleep-clinic-patient-portal-demo.tanglement.dev](https://sleep-clinic-patient-portal-demo.tanglement.dev)**

All patients are invented, and nothing here is medical advice.

![A patient diary with a recommendation and a chart of recent nights](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sleep-clinic-patient-portal/docs/main.webp)

## Try it

The demo is shared, so earlier visitors may have changed the data. These steps assume a fresh start.

1. On **Patient**, Lena S. is selected and the card says **Tighten the sleep window**. Set **Minutes asleep** to 440 and **Minutes in bed** to 450, then press **Save night**. The card changes to **Keep the schedule**.
2. Set **Minutes asleep** to 500, with 450 in bed, and press **Save night**. The night is refused and the form shows why.
3. Press **Ask my care team to review my diary**, then open **Clinician queue**. Dev K. is first, after six low nights in a row. Lena is second.
4. On Lena's entry type a note and press **Resolve with note**. Back on **Patient**, her card shows the note.

## Screens

| Screen | What it does |
|---|---|
| Patient | A recommendation, a chart of up to seven nights, a form to log a night and a review request |
| Clinician queue | Patients with a run of low nights or a review request, each with a box for a note. A note clears a request. A low run stays until better nights are logged |

## Why it is built this way

- **The recommendation is a fixed rule.** It averages sleep efficiency over up to the last seven nights, and waits for five. The average decides whether the advice is to go to bed later, hold or go to bed earlier. It only advises: no stored schedule is changed.
- **A run of low nights goes to a person first.** When the latest three nights are each under 80% after rounding to one decimal, the advice says the care team will look before any change. This comes before the five night minimum.
- **The server checks each night.** A night sent from the form is refused when minutes asleep exceed minutes in bed, or time in bed is under 60 or over 840 minutes. Decimals are cut to whole numbers before the check.
- **A low streak outranks a request.** The queue puts a patient whose latest three or more nights are all low above one who only asked for a review.

![The clinician queue with two patients](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sleep-clinic-patient-portal/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[React screens] --> G[Query endpoint in Go]
  G --> S[(In-memory store)]
  S --> R[Weekly rule]
  S --> Q[Clinician queue order]
```

## Stack

| Part | Choice |
|---|---|
| Server | Go standard library, with its own small query executor |
| Screens | React 18, TypeScript, Vite |
| Data | In memory, reset on restart |
| Packaging | One Dockerfile |

## Run it

Needs Go 1.22 or newer, a C compiler for the race detector, and Node.js with npm.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/sleep-clinic-patient-portal
go test -race ./...
cd web
npm install
npm run build
cd ..
go run ./cmd/server   # then open http://localhost:8080
```

## Technical details

**API.** `internal/portal/graphql.go` handles queries, mutations, aliases, arguments, variables and nested fields. It has no schema validation, fragments or directives, and no schema query. The server also answers `GET /health`.

**Privacy and limits.** There is no sign-in: the "Signed in as" list picks any patient, and anyone can open the clinician queue. All visitors share one store. Logging a date again replaces that night.

**What is not included.** No database, no accounts, no reminders and no AI model.

**Tests.** The Go tests are in `internal/portal`. The screens have a type check during the build and no tests of their own.
