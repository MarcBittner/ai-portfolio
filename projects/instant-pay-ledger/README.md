# instant-pay-ledger

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://instant-pay-ledger-demo.tanglement.dev

![payout screen with one unknown payout and one waiting on the partner](docs/screenshot.png)

An hourly worker finishes a shift and wants the money on their pay card now. The bank or card partner may time out after it has already paid, send the same notice twice, or never send it. This demo pays each request once, keeps the money reserved while the answer is unknown, and lists what disagrees with the partner. All data is invented.

## Try it

1. Press **Reset demo**. Choose worker **Ana R.**, type **60** in **Amount (USD)**, keep **Instant to pay card**, choose **Times out after paying** under **Partner behaviour**, then press **Get paid now**. The payout is *unknown* and the $60 stays reserved.
2. Press **Send the same request again**. You get the same payout back and nothing is paid twice.
3. Press **Run reconciliation**. One break appears: our ledger says *unknown*, the partner says *paid*. Press **Apply partner record** and it settles.
4. Choose **Sends the webhook twice**, type **25** and press **Get paid now**. The **Audit trail** shows the second delivery ignored.
5. Choose worker **Mei L.** and press **Get paid now**: her card is not active. Press **Next step** in her row, then **Get paid now** again.

## Why it is built this way

- The money is reserved and saved before the partner is called, so a crash or timeout cannot let the same balance be spent twice.
- Every request carries an idempotency key, and the partner gets the payout id as its reference. A retry on either side finds the first attempt.
- Balances are never stored. They are summed from an append-only double-entry ledger, and the database refuses edits to it.
- A payout status only moves forward, so a late or repeated webhook cannot reopen a settled payout.

## Technical details

- Python, FastAPI (`/docs`) and SQLite with unique constraints, one append-only trigger and one transaction per state change. One HTML page without a build step.
- Webhooks arrive at `/webhooks/partner`, signed with HMAC-SHA256 and deduplicated by event id. The secret is a fixed demo value.
- The bank and card partner is simulated inside the app. A return can be simulated on a settled bank transfer.
- Tests cover double requests, overdraw, timeout, duplicate and out-of-order webhooks, a lost webhook, decline, bank return, bad signature and the append-only rule.
- Not included: sign-in, real partner APIs, fees, holds and tax. Data is in memory, shared by visitors and reset on restart.

```sh
docker build -t instant-pay-ledger . && docker run -p 8080:8080 instant-pay-ledger
```
