# deposit-replay-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://deposit-replay-gate-demo.tanglement.dev

![a build blocked because four cases leave the wrong balance](docs/screenshot.png)

A money app that holds dollar, pound and euro balances gets its deposit news from a banking partner. The partner sometimes sends the same deposit twice, sends a cancellation before the deposit, or delivers two card payments at once. A careless change to the code then creates or loses money. This page replays that traffic against a new build and blocks the release if any balance comes out wrong. All accounts and events are invented.

## Try it

1. Leave all four boxes under **Build under test** empty and press **Replay partner traffic**. The red banner says the release is blocked and the table shows each wrong balance.
2. Tick **Apply each partner event once** and press **Replay partner traffic** again. The first case now shows **PASS** and the banner counts three failures.
3. Tick **Remember early reversals**, **Read amounts exactly** and **Check the balance while spending**, then replay. The banner reads **Release ready**.
4. Read **Recent replays**. Each run is listed with the safeguards it had and its decision.
5. Press **Send an unsigned deposit**. It is refused with 401 and nothing is credited.

## Why it is built this way

- Each safeguard is a condition inside one MongoDB document update, so it holds without locks or transactions.
- The replay makes copies that arrive together all read before any of them writes. The collision then happens on every run, not by luck.
- The release settings live in `release.json`. CI replays the same cases against them and fails if one is wrong, so a safeguard cannot be switched off unnoticed.
- A queue consumer reports only the failed messages, so the good ones in a batch are not processed again.

## Technical details

- TypeScript on Node 22: Express API, MongoDB 7, React 18 screen built with esbuild.
- `POST /v1/partner/events` takes a JSON event with an HMAC-SHA256 signature in `x-partner-signature`. Set `PARTNER_SECRET`, or a random one is made at start.
- `src/lambda.ts` is the same handler as an AWS Lambda reading from SQS. `infra/stack.ts` is an AWS CDK stack for the queue, dead-letter queue, function and alarm.
- Tests cover each safeguard on and off, the signed webhook, the replay API, the queue consumer and the CDK template. All run in CI against a real MongoDB.
- Not included: a real banking partner, sign-in, currency conversion, card reversals. The AWS stack is tested as a template and has not been deployed to AWS.
- The database starts empty on restart, and visitors share the replay history.

```sh
docker build -t deposit-replay-gate . && docker run -p 8080:8080 deposit-replay-gate
```
