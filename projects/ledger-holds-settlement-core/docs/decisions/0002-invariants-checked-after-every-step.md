# 0002 Seven invariants, checked after every step

Status: accepted

`Core.Book.invariants/1` recomputes from the log: each transaction nets to zero, the whole log nets to zero, stored balances equal the sum of the log, no customer's available balance is below zero, no hold is captured past its amount, the log sequence has no gaps, and one transaction exists per idempotency key.

The StreamData properties and the `/api/check` endpoint run random operation sequences (deposits, transfers, holds, captures, approvals, interest, processor events, retries) and check all seven after every step. A new feature is not done until the generator can produce its operations.
