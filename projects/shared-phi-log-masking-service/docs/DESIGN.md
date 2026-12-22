# Design: shared PHI log masking

Status: proposed. Audience: product teams that log requests touching Medicare data, and the platform team.

## Problem

Every product team writes its own log scrubbing, so each misses something different. A Medicare
Beneficiary Identifier (MBI) in a free-text note reaches the log store, and cleaning it out later
means purging indexes and filing an incident.

## Goals

- One definition of each identifier, tested once, used by every team.
- A team can choose what it needs without editing shared code.
- A change to a team's rules shows its effect on real-shaped traffic before it ships.

## Not goals

- Masking data at rest in databases.
- Finding names or street addresses. Pattern rules cannot do that reliably.

## Design

A small Go service with one call, `POST /v1/mask`, and a Python client that plugs into the standard
`logging` module. Each team has a policy: which identifiers to detect, whether to replace them with a
label or a keyed token, and which fields to leave alone.

`POST /v1/review` runs the current and proposed policy over the team's sample traffic and returns a
verdict: `block`, `needs a reason` or `safe`. Turning off MBI or SSN detection always blocks.

## Decisions

1. **The client fails closed.** If the service cannot be reached, the line is replaced, not sent raw.
   We lose some debugging detail during an outage and keep the data.
2. **Tokens are keyed hashes.** The same beneficiary gets the same token, so an engineer can follow one
   person across lines without seeing the identifier. A plain hash would be reversible by guessing.
3. **The service never logs a caller's line.** It logs team, line count and counts per kind.
4. **Field skips are explicit and visible in review.** They are the usual way a leak gets in.

## Alternatives considered

- A library per language: no network hop, but rules drift between versions.
- Scrubbing at the log store: one place to change, but the raw value has already left the service.

## Open questions

- Latency budget for services that log in a hot path. Batching in the client is the likely answer.
- Who approves a policy that blocks: the team lead or the security officer.
