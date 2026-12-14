# ADR 001: queue translation jobs

Status: accepted

## Context
Translating a page means many small provider calls. A provider can time out, rate limit or return text that breaks a placeholder. Doing this inside the request that asked for it ties page loads to the slowest provider and loses work on a crash.

## Decision
The API only records phrases and enqueues one BullMQ job per phrase. A worker calls the provider, validates the result and stores it. Delivery reads stored translations and never calls a provider.

## Consequences
- A provider fault costs a retry, not a page load. Three attempts with exponential waits, then the job is failed with its reason.
- A duplicate request queues only phrases that have no usable translation.
- The queue adds Redis to run. The demo runs one local instance with no persistence.
- Moving an older worker onto this path is a change of the job handler, not of the API.
