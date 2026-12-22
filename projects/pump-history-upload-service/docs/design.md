# Software design: pump history upload service

## Requirements

Each requirement has at least one test carrying the same id (`[Trait("req", ...)]`). `TraceabilityTests` fails the build when the two lists differ.

| Id | Requirement |
|----|-------------|
| REQ-01 | Uploading history that is already stored adds nothing and counts duplicates. |
| REQ-02 | A record that differs from the stored record with the same pump and sequence number is not overwritten. The upload is marked for review. |
| REQ-03 | A batch with an unknown record type, an impossible value or a future time is rejected whole. |
| REQ-04 | A rejected batch is kept as a dead letter and can be replayed after the parser is fixed. |
| REQ-05 | Missing sequence numbers are reported until the records arrive. |
| REQ-06 | Time in range uses 70 to 180 mg/dL, both ends included. |
| REQ-07 | No percentages are shown when sensor coverage is under 70 percent. |
| REQ-08 | The REST API answers malformed requests with a problem response and the field at fault. |

## Interface

| Call | Result |
|------|--------|
| `POST /api/uploads` | `202` with `Location`; `400` problem details; `429` when the demo is full |
| `GET /api/uploads/{id}` | status: `queued`, `processed`, `needs_review` or `dead_letter` |
| `GET /api/uploads/{id}/document` | the upload exactly as received |
| `POST /api/uploads/{id}/replay` | `202`, or `409` unless the upload is a dead letter |
| `GET /api/patients/{id}/report` | time in range, coverage, gaps, last day of readings |

The full schema is at `/swagger`. A record is `{seq, type, at, value, unit}`; `type` is `cgm`, `bolus`, `basal` or `alarm`.

## Flow

1. The API writes the raw document to the document store, then adds a queued row in PostgreSQL.
2. A background worker claims the oldest queued row of a pump with `FOR UPDATE SKIP LOCKED`.
3. The parser checks the whole batch. Events are inserted under the key `(device_serial, seq)` in the same transaction that marks the upload.
