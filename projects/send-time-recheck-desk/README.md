# send-time-recheck-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://send-time-recheck-desk-demo.tanglement.dev

![main screen](docs/screenshot.png)

A lending app texts members to remind them that a repayment is due. The list of who to text is built hours before it is sent, so some people have since repaid or asked for no more texts. This demo checks every person again at the moment of sending, and recovers safely when the text provider stops answering. All members, phone numbers and events are invented.

## Try it

1. Press **Reset sample data**. The heading says 14 repayment texts are about to go out from a 6:00 AM list, and **Changes since the 6:00 AM list** shows three of them.
2. Press **Recheck against live data**. The heading changes to **7 of 14 texts would be wrong if sent as listed**. The **Status** and **Why** columns show 8 to send and 6 held.
3. Press **Draft wording with AI**. Under **The text** you see the message and whether a model wrote it or it is the rule-based standard wording.
4. Press **Send 8 texts**. The provider times out. All 8 show **Unknown**, and two new changes arrive.
5. Press **Retry safely**. The heading reads 7 members texted once each, 0 second texts. A box shows what a blind resend would have done.

## Why it is built this way

- Consent, balance and local time are checked again inside the send itself, not only on the recheck screen. A list or a browser tab can be hours old.
- Each message has a key made from the campaign and the phone number. A retry asks the provider which keys it already has, so two profiles or two attempts cannot make two texts.
- A timeout is recorded as unknown, not failed. A plain send is refused until the retry has settled it.
- A model may write the wording, but code fills the amount and date and rejects drafts with its own numbers, links, fee threats or no STOP line. The wording locks once a send starts.

## Technical details

- TypeScript on Node 22 with Express, React 18 built with Vite.
- One process and one Docker image. The campaign is held in memory, shared by all visitors, and lost on restart.
- The text provider is a stand-in inside the app. It loses the answer to the first batch after accepting 4 messages. No real text is sent.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it fails, the standard wording is used.
- `/health` answers 200. `/metrics` gives send, timeout, lookup and held counts as plain text.
- A provider timeout answers 424. A send that is not safe answers 409.
- Tests (Vitest): the send-time rules, the timeout and recovery, the wording checks, and the HTTP status codes.
- Not included: sign-in, a real provider, a database, a scheduler for held texts, a mobile client, browser tests.

```sh
docker build -t send-time-recheck-desk . && docker run -p 8080:8080 send-time-recheck-desk
```
