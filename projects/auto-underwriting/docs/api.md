# HTTP API

JSON, camelCase. Enums are strings (`"Approve"`, `"PullFailure"`). Money is integer cents. Times are ISO 8601 UTC.
Errors from business rules are `{ "code": "...", "message": "..." }`; validation and server errors are RFC 7807 problem details
(`{ "title", "status", "detail" }`). A 404 for an unknown id on a reviewer write is `not_found`; on a read it is problem details.
Request bodies over 16 KB get 413; too many requests from one address get 429.

Type names refer to the C# records in `src/Underwriting.Contracts` and `src/Underwriting.Api/Stores.cs`.

## Reading

| Request | Response |
| --- | --- |
| `GET /health` | `{ status: "ok", store: "memory" \| "sqlserver" }` |
| `GET /api/config` | `Config` |
| `GET /api/rules` | `{ current: RuleSet, versions: [{ version, effectiveFrom }] }` |
| `GET /api/applications` | `ApplicationSummary[]`, newest first, at most 50 |
| `GET /api/applications/{id}` | `ApplicationDetail`, 404 |
| `GET /api/reviews` | `ReviewView[]`: unresolved by SLA, then resolved; at most 50 |
| `GET /api/audit?applicationId=` | `AuditEntry[]`, newest first, at most 100 |

```ts
Config = {
  store: string, demo: boolean, leaseSeconds: number,
  reviewers: string[],                       // demo identities: ["alex","blair","casey"]
  reasonCodes: { code: string, text: string }[],
  presets: { id: string, label: string, description: string, application: SubmitRequest }[]  // [] when demo is off
}
SubmitRequest = { applicantName: string, ssn: string, loanAmountCents: number, termMonths: number,
                  collateralValueCents: number, statedMonthlyIncomeCents: number }
ApplicationDetail = {
  id: number, applicantName: string, ssnLast4: string, submittedAt: string,
  loan: { loanAmountCents, termMonths, collateralValueCents, statedMonthlyIncomeCents },
  decision: DecisionRecord,                  // { inputs, pulls, ruleSetVersion, result, decidedAt }
  finalOutcome: Outcome | null,              // null while under review
  review: ReviewView | null,
  audit: AuditEntry[]                        // oldest first
}
ReviewView = { ...ReviewCase without lastActionKey, applicantName: string, loanAmountCents: number,
               claimed: boolean /* lease still live */, overdue: boolean /* unresolved and past slaDueAt */ }
```

`ReviewView.reasons` says why a case exists. For a referral each entry is the id of a rule that did not pass (`DTI`,
`CREDIT_HISTORY`, `IDENTITY`; names are in `GET /api/rules`) or `unavailable:<source>` for a data source that did not answer.
For a decline override it is the single free-text reason the reviewer gave. These are not adverse-action codes; those are in
`reasonCodes`.

`DecisionRecord.result` = `{ outcome, riskTier, aprMinBps, aprMaxBps, monthlyPaymentCents, rules: [{ ruleId, name, verdict, observed, limit, reasonCode }], adverseActionReasons: string[], conditions: string[], exception, unavailableSources: string[] }`.
`pulls[]` = `{ source, status: "Ok"|"Failed"|"TimedOut"|"CircuitOpen", attempts, durationMs, detail }`.

## Writing

Reviewer requests carry `X-Reviewer: alex` (one of `Config.reviewers`, else 401 `unknown_reviewer`). This is a demo stand-in for single sign-on.
With the demo off the header is not honoured: `reviewers` is empty, and every reviewer request, as well as submitting,
reading applications, reviews, the audit log and replay, is 401 until real sign-in exists.

Every submission field is required. Bounds: name 2-100 characters, no control characters, runs of spaces collapsed to one;
SSN `ddd-dd-dddd` or nine digits; loan 1 to 100,000,000 cents; term 1-600 months; collateral 1 to 1,000,000,000 cents;
stated income 100 to 100,000,000 cents a month.
A reviewer reason is 10-500 characters and may not contain an SSN-like number or, as a whole word in any case, any part
(two characters or more) of the applicant's name (400 `invalid_reason`), because it is copied into the audit log.

Once a submission has started pulling data it is finished and saved even if the client disconnects (the server gives up
after 60 seconds). Concurrent submissions with the same key and body share one data pull. A newly published rule set
takes effect within 30 seconds.
When the database is busy, a write returns 503 `busy` with a `Retry-After` header.

| Request | Response |
| --- | --- |
| `POST /api/applications` + header `Idempotency-Key` (8-100 chars of `A-Za-z0-9_-`), body `SubmitRequest` | 201 `{ application: ApplicationDetail, duplicate: false }`; repeat: 200, `duplicate: true`; same key, other body: 409 `idempotency_key_reuse`; 400; 401 `unknown_reviewer` when the demo is off; 429 `demo_cap` (demo only) |
| `POST /api/applications/{id}/replay` | 200 `{ matches: boolean, ruleSetVersion, recorded: DecisionResult, replayed: DecisionResult }`, 404 |
| `POST /api/applications/{id}/override` + `X-Reviewer`, body `{ reason }` | 201 `ReviewView`; 404; 409 `not_declined` / `override_exists`; 400 `invalid_reason` |
| `POST /api/reviews/claim-next` + `X-Reviewer` | 200 `ReviewView`, 204 when nothing is claimable |
| `POST /api/reviews/{id}/claim` + `X-Reviewer` | 200 `ReviewView`; 404; 409 `claimed` / `four_eyes` / `already_resolved` / `conflict` |
| `POST /api/reviews/{id}/actions` + `X-Reviewer` + `Idempotency-Key`, body `{ action: "Approve"\|"Decline"\|"RequestInfo", reason, reasonCodes: string[] }` | 200 `ReviewView`; 404; 409 `not_claimed` / `four_eyes` / `already_resolved` / `conflict` / `idempotency_key_reuse`; 400 `invalid_reason` / `invalid_reason_codes` |

## Demo controls (only when `Demo:Enabled`)

| Request | Response |
| --- | --- |
| `GET /api/demo/providers` | `[{ source: "credit-bureau"\|"income"\|"identity", outage, failNext, latencyMs }]` |
| `POST /api/demo/providers/{source}` body `{ outage?, failNext?, latencyMs? }` | 200 the new settings, 404; 400 when `failNext` is not 0-20 or `latencyMs` not 0-10000 |
| `POST /api/demo/reset` | 200; clears applications and provider switches |

## Presets and the fake providers

In demo mode only SSNs starting with 9 are accepted (never issued to people), so a real one cannot be typed in.
The fake providers are deterministic: the same SSN always gets the same data. These last four digits are fixed;
any other SSN gets plausible data derived from a hash of it.

A source is paused (`CircuitOpen`) after 5 calls in a row fail because the source is unhealthy: a timeout, a transport
error, 408, 429 or 5xx. Other errors do not count, and neither does the `bureau-outage` preset, whose failure is
specific to that applicant; the demo outage switch does count.

All presets ask for 18,000.00 over 60 months, collateral 22,000.00, stated income 7,000.00 a month.

| id | SSN | Bureau (score, accounts, derogatories, bankruptcies, monthly debt) | Income (verified, months) | Identity | Expected |
| --- | --- | --- | --- | --- | --- |
| `clean` | 900-00-0001 | 765, 9, 0, 0, 900.00 | 7,000.00, 48 | Match, 0 alerts | Approve |
| `thin-file` | 900-00-0002 | none, 1, 0, 0, 150.00 | 7,000.00, 30 | Match, 0 | Refer (PolicyReferral) |
| `high-dti` | 900-00-0003 | 700, 7, 0, 0, 3,200.00 | 7,000.00, 60 | Match, 0 | Decline (DEBT_TO_INCOME) |
| `bureau-outage` | 900-00-0004 | the bureau always fails for this SSN | 7,000.00, 40 | Match, 0 | Refer (PullFailure) |
| `identity-mismatch` | 900-00-0005 | 720, 8, 0, 0, 800.00 | 7,000.00, 36 | Mismatch, 1 | Refer (DataConflict) |
