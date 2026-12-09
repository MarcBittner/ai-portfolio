# Runbook

First, for every alert: any message that mentions gas, smoke, fire or water is handled by phone now. Do not wait for the fix.

## dead-letter-queue
Messages failed triage 3 times and are parked for 14 days. Nothing was lost; nobody has been sent.
1. Read the messages in the queue and phone anything urgent.
2. Find the error: search the triage function's logs for `triage_failed`.
3. Fix the cause (table throttling, a missing permission, a bad deploy; roll the deploy back first).
4. Redrive the queue. Redelivery is safe: a message that already has a work order is skipped.
5. Confirm the queue is at 0 and the monitor has recovered.

## triage-errors
The triage function is logging `triage_failed`. Check the last deploy, then the table and the permissions. Messages stay queued and retry.

## model-fallback
The model is unavailable and keyword rules are reading messages. Hazard rules and approvals still apply.
Rules miss indirect wording ("the thing that keeps food cold is warm"), so review the `question` category by hand until it recovers.
