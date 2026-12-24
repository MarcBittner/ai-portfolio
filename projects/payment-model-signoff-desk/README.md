# Payment Model Sign-off Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payment-model-signoff-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A health agency plans a new way to pay doctors and hospitals. Six people each sign off one part of the plan.
Then somebody moves a date, and a signature quietly stands for something that is no longer true.
This desk shows whose sign-off falls before the change is saved.

**Live demo: [payment-model-signoff-desk-demo.tanglement.dev](https://payment-model-signoff-desk-demo.tanglement.dev)**

The plans, the leads and the house rules are invented.

![Six sections of a payment model plan, one of them signed before a date moved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-model-signoff-desk/docs/screenshot.png)

## Try it

1. The form asks to start the performance period on October 1, 2027. Press **Show what this touches**. It breaks 2 checks and withdraws 4 sign-offs. Operations is not touched. Nothing is saved yet.
2. The desk offers December 15, 2027, the closest date that breaks no check. Press the button **Use** with that date. Then press **Save this change**. Five sections now read **Confirm again**.
3. Open **Payment**. Type a new date in **First payment**, press **Rehearse a clash: let a colleague save first**, then **Save**. Both dates are shown and you choose.
4. Press **Confirm** on each section that asks for it.
5. Press **Send to clearance**. The desk refuses while a sign-off is open, and names the section. Once all hold, **Clearance packages** shows the frozen copy.

## Screens

| Screen | What it does |
|---|---|
| Sign-offs | Where each section stands, what moved since it was signed, and a trial run of a change |
| Section | Its answers, who else reads them, its checks with the numbers used, and the signature |
| History | Saved answers, sign-offs and packages, with the sign-offs a change withdrew |
| Clearance packages | Frozen copies, next to what the plan says now |

## Why it is built this way

- **A sign-off rests on what its checks read.** The desk notes each answer a check asks for while it runs, and stores those answers with the signature. If cost sharing does not change, the notice date is not read, so moving it withdraws nothing. It knows only the 16 checks in `plan/checks.go`.
- **Moving a date back brings the sign-off back.** The desk compares values, not times of change. A test makes 4,000 random plans and confirms that a section with the same stored answers has the same check results. The lead is not told that the date moved and came back. **History** shows both changes.
- **A late save shows both answers.** A save carries the revision on screen when typing began. If somebody saved in between, the API returns the type `AnswerConflict` with both values. Two people can still save different answers that disagree. The checks catch that only where a rule covers it.
- **A lead can only sign what the page has shown.** Signing sends the plan revision on screen. If an answer the section rests on is newer, the desk refuses and names it. It cannot know whether the lead read the page.
- **The screens and the API are tested against one schema.** A Go test checks the nine operations in `web/src/operations.graphql` against `graph/schema.graphqls`. The TypeScript types come from the same two files, written by `graphql-codegen`. No test checks that they were written again after an edit.

![The October start date breaks two checks, and December 15 is offered instead](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-model-signoff-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screens] -->|Apollo Client| G[GraphQL API in Go]
  G --> R[Rules: checks, sign-offs, trial runs]
  G --> S[Store: one locked plan per write]
  S --> R
  S --> D[(PostgreSQL)]
```

## Stack

| Layer | Choice |
|---|---|
| Screens | TypeScript, React 19, Apollo Client, USWDS components through `@trussworks/react-uswds` |
| API | Go, GraphQL with gqlgen |
| Data | PostgreSQL through pgx |
| Tests | Go tests against a real PostgreSQL, Vitest with Testing Library and axe |

## Run it

Needs Docker.

```bash
docker build -t signoff-desk .
docker run --rm -p 8080:8080 signoff-desk
```

Then open `http://localhost:8080`. The tests need Go 1.26, Node 22 and a PostgreSQL address:

```bash
export DATABASE_URL=postgres://postgres:postgres@localhost:5432/app
go test ./...
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** no sign-in. A random room name in the browser keeps each visitor's plans apart. **Copy link to this copy** shares that room, and whoever has the link can edit.
- **Limits:** 200 rooms, the least recently used goes first. Six plans in a room. **History** lists the newest 500 entries. A request is at most 64 KB.
- **Restart:** the container makes a new database at each start, so visitors get the sample plans again. An open page that held changes says so. Set `DATABASE_URL` to keep data.
- **Live updates:** the page asks for the plan revision every 5 seconds, and stops when hidden or left alone for 5 minutes.
- **Accessibility:** labels, a skip link, focus moved to results, status messages read aloud, and words beside each color. The axe test covers the sign-offs screen. It is not a full Section 508 audit.
- **Not included:** real roles. **You are the** is a label written to the history, not a permission.
