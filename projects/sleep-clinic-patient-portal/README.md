# sleep-clinic-patient-portal

![The patient diary with a weekly recommendation and a seven-night efficiency chart](docs/screenshot.png)

A small working version of a consumer telehealth product: patients keep a sleep diary and get a weekly recommendation, and a clinician sees who needs attention first. One Go GraphQL API sits behind two React screens.

**Live:** https://sleep-clinic-patient-portal-demo.tanglement.ai · all patients are invented, nothing here is medical advice.

## Try this (about three minutes)

1. **Patient tab, Lena.** Her average sleep efficiency is under 85%, so the app says to tighten the sleep window. Log a night with 440 minutes asleep in 450 in bed and the advice updates.
2. **An impossible night.** Enter 500 minutes asleep in 450 in bed. The API rejects it and the form shows why.
3. **Ask for a review,** then open the **Clinician queue**. Dev K. is first (six nights in a row under 80%), Lena second because she asked.
4. **Resolve** Lena's review with a note, and read the note back on her patient card.

## Why it is built this way

- **The recommendation is a rule, not a guess.** Below 85% average efficiency the time-in-bed window shrinks by 15 minutes, 90% or better widens it, and three nights in a row under 80% go to a person. A clinician can read and argue with every line of it.
- **The API is GraphQL, so each screen asks for exactly what it draws.** The patient chart and the clinician queue are two queries over one schema; computed fields such as the weekly summary only run when a query selects them.
- **Validation lives in the API.** A night that cannot be true is rejected where it is stored, not only in the form.
- **A clinician outranks a convenience.** A low streak sorts above a patient-requested review.

## Run it locally

```bash
cd projects/sleep-clinic-patient-portal
go test -race ./...
(cd web && npm install && npm run build)
go run ./cmd/server        # http://localhost:8080
```

## Technical details

- Go 1.22, standard library only. `internal/portal/graphql.go` is a small GraphQL executor (queries, mutations, aliases, arguments, variables, nested selections, `__typename`). It has no schema validation, fragments, directives or introspection, and says so with an error when asked for them.
- Storage is an in-memory store behind a mutex, reset on restart. A Postgres repository would replace `Store`; the schema and rules would not change.
- React 18 and TypeScript with Vite; the Go server serves the built files and `/graphql`, plus `GET /health`.
- Container: multi-stage Dockerfile, `PORT` from the environment, 128 MB.
