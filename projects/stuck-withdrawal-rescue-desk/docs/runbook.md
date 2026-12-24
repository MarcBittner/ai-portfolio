# Runbook: a withdrawal has not arrived

For the engineer on call. The rule behind every step: the chain mines at most one transaction per nonce, so a retry is safe only on the nonce that is already in use.

## 1. Find the head of the queue

Read the first line on the page, or `headline.blocker` in `GET /api/desk`. Work on that withdrawal first. Later nonces cannot be mined before it.

## 2. Read its state

| State | Meaning | Move |
|---|---|---|
| Stuck: offers x, costs y | The offer is below the base fee | **Speed up**. If the fee ceiling forbids it, raise the ceiling or wait |
| Signed, not in our node | Lost before or after sending, or dropped from the pool, or its block was replaced | **Send same bytes** |
| Waits for nonce n | Healthy. An earlier nonce is the problem | Fix nonce n |
| In a block, n of m | Mined, may still be replaced | Wait |
| Nonce used by someone else | The key signed outside this desk | Treat as a key incident first, then **Send again** once final |
| Failed on chain, not paid | The nonce is used, no money moved | Find the reason, then **Send again** |

## 3. Do not

- Send again on a new nonce because an explorer or our node says "not found". The signed bytes stay valid until the nonce is used.
- Treat a cancel as done before it is final.
- Post to the ledger by hand. It is booked from the `paid` event.

## 4. Two nonces for one withdrawal

If somebody has already sent it again, paste the queue under **Check your own queue**. Cancel the higher nonce before you free the lower one. Until that cancel is out, the check marks every move that could set the queue moving as **Could pay twice**.

## 5. Close

**Payments on chain** and **Booked in the ledger** must agree and **Paid twice** must be 0.

## Signals

- Logs are JSON lines. `traceId` joins the lines of one withdrawal.
- Set `OTEL_EXPORTER_OTLP_ENDPOINT` to send the traces to a collector.
- "events stay in the outbox" in the log means the broker is away. They go out by themselves when it is back.
- 424 from the API means the Ethereum node did not answer. In this demo **Reset sample data** starts a new one.
