# Design: partner claims and roster intake

## Problem
Partners deliver rosters and claims as files (daily or monthly) and as events. Practice-level numbers must stay right when deliveries are late, repeated, reordered, cut off or malformed.

## Shape
partner file -> S3 -> splitter -> SQS -> consumer -> PostgreSQL (RDS)
partner event -> API (HMAC check) -> SQS -> same consumer
SQS redrive policy -> dead-letter queue -> operator redrive

One consumer for both paths, so ordering and duplicate rules exist once.

## Failure modes
| Failure | Behaviour | Why |
|---|---|---|
| File cut off | Held whole; trailer count does not match | A partial load looks like a drop in utilisation |
| Column renamed or added | Held whole, with the diff in the reason | Guessing a mapping corrupts silently |
| Same file sent twice | Skipped by content hash | Partners resend |
| Duplicate or redelivered message | No-op: write only if version is newer | SQS standard queues are at-least-once |
| Out-of-order adjustment | Older version ignored | Ordering comes from the data, not the queue |
| Worker dies after write, before ack | Redelivered after visibility timeout; no-op | Same rule covers it |
| Claim before its roster row | Retried with exponential backoff, then DLQ; redrive after the roster lands | Self-heals in the common case |
| Poison record | DLQ after 3 receives, payload kept | One bad record must not block a feed |
| Forged or altered event | Rejected before the queue | HMAC over the raw body |

## Trade-offs
- Standard queue, not FIFO: versioned upserts give ordering without FIFO's throughput limit and message-group design. Cost: the partner must supply a version. Where one does not, derive it from the file's business date and hold ties for review.
- One message per record: simple retries and dead letters. Cost: request volume. Above a few million records a month, send S3 byte ranges per chunk and keep per-record quarantine in a table.
- Upsert keeps the current version only. History for audit and restatement belongs in the raw files in S3 (versioned, immutable); replaying them rebuilds the table.
- Bad records share the retry budget with waiting ones. It wastes two attempts and keeps one code path.

## Not atomic yet
Splitting a file and marking it loaded are two steps. A crash between them resends some records, which versioned claim writes absorb. Sending to SQS from a database transaction needs an outbox table; that is the next change for a production build.

## Scaling
- Consumers scale on queue age, not depth. Alarm when the oldest message exceeds the feed's freshness target and on any DLQ arrival.
- Partition claim lines by service month; index on member.
- Separate queues per partner when one partner's backfill would delay others.
- Practice totals are computed on read here; at volume, maintain them as a table updated per changed claim or rebuilt per load.

## Security
Protected health information would need KMS on S3, SQS and RDS, per-partner IAM roles and secrets, no payloads in application logs, and a restricted DLQ viewer.

## What the live demo runs
The queue is an in-process implementation of SQS semantics on a logical clock and the store is SQLite in memory. An SQS adapter implements the same interface and shares the contract test, which runs it against an emulated SQS. No AWS account is behind the public page.
