# platform-decision-record-desk

![The decision desk: weighted options, platform standards check and a decision record](docs/screenshot.png)

A desk for the question every large engineering organisation argues about: where should this new capability live, and who agrees? A team brings a design question, sets what matters to the business, and sees the options ranked, each one checked against the platform standards the other teams already follow, with the weights that would change the answer. The outcome becomes a reviewed decision record that lists the tests and rollout the chosen option needs.

The two scenarios use health-plan diagnostics: where genetic-test prior-authorization rules run, and how lab results reach the analytics platform. All data is invented.

**Live:** https://platform-decision-record-desk.demo.tanglement.ai

## Try this (about three minutes)

1. **Pick the prior-authorization question** and leave every weight at 3. The monolith wins, the hosted rules engine is flagged for API-key auth and no audit log.
2. **Raise testability and reversibility to 5, set the rest to 0.** The ranking changes. The "what would change the answer" lines show how fragile a win is.
3. **Choose the event-driven service and propose it.** The desk refuses: it is not ranked first (say why) and departs from the platform standards (record an exception for each).
4. **Fill those in and propose.** The record is created as `proposed` and the right-hand text shows its verification and rollout plan.
5. **Review as `bo` (engineer) and `cy` (engineer).** Still not accepted: it needs an architect. Request changes as an architect, then approve: it is accepted only when no change request is outstanding.
6. **Choose the hosted rules engine.** It records but is rejected: it breaks two blocking standards (shared identity provider, audit log on member data).

## Why it is built this way

- **Trade-offs are explicit.** Weights are visible numbers, and the desk reports which single weight flips the winner.
- **Consistency is checked, not hoped for.** Standards are data. A departure is either an exception with a written reason or, for security standards, a block.
- **Decisions have an acceptance rule.** Two approvals, one from an architect, no outstanding change request, and the author cannot review their own record.
- **The record carries practice.** Tests and rollout steps are derived from the chosen option: contract tests, audit-log tests, idempotency tests for queues, shadow mode and blue-green cutover.

## Run it locally

```bash
cd projects/platform-decision-record-desk
go test -race ./...
PORT=8080 go run ./cmd/server
```

## Technical details

- **Stack:** Go 1.22 `net/http`, no framework or dependencies; single embedded HTML page; in-memory state; `GET /health`; `$PORT`.
- `internal/advisor/score.go`: weighted scoring, standards drift, single-weight sensitivity; `store.go`: proposal rules and acceptance; `adr.go`: Markdown record.
- API: `GET /api/catalog`, `POST /api/analyse`, `POST /api/decisions`, `POST /api/decisions/{id}/reviews`, `GET /api/decisions/{id}/adr.md`.
- CI: `projects-ci` job `platform-decision-record-desk` runs gofmt, vet and `go test -race`.
