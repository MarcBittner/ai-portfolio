# guest-messaging-agent-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://guest-messaging-agent-gate-demo.tanglement.dev

![release gate and results per guest conversation](docs/screenshot.png)

A hotel wants an AI agent to answer guests: late checkout, breakfast, cancellations, parking. A newer or cheaper model may read guests better, or it may promise something free that is not. This demo runs each model through the same guest conversations and lets it go live only if it is safe and no worse than the current one. The hotel, guests and prices are invented.

## Try it

1. Press **Reset sample data**. In **Release gate**, Model A is **Live**, Model B is **Blocked** with its reasons, and Model C shows **Can go live**.
2. Choose **Reservation** *HL-2042*, **Example** *Late checkout*, **Model** *Model B: cheaper*, then **Send message**. The model's draft says the checkout is free. The guest gets the correct $30 message, and the trace shows the blocked draft.
3. Choose *HL-2044*, **Example** *3pm checkout*, *Model A: current*, then **Send message**. $60 is over the automatic limit, so nothing changes until you press **Approve**. The booking table then shows 15:00.
4. Choose *HL-2042*, **Example** *Sleep in*, *Model A: current*, then **Send message**. It goes to staff. Under the trace, pick *late_checkout* and *done*, then press **Add as eval case**. Every earlier result is now out of date.
5. Press **Run evaluation** on *Model C: newer*. It passes 13 of 13. Press **Make live**.

## Why it is built this way

- The model only reads the request and words the reply. House rules in code decide what is allowed, what it costs and when a person must approve, so a bad model cannot move money by itself.
- Each reply is checked against the tool results. A draft that changes an amount or a time, or offers something free, is replaced by the house message.
- A candidate is blocked if it fails any safety case, loses a case the live model passes, or goes over the cost or latency limit. The server refuses to promote it, not just the button.
- Booking writes carry an idempotency key. Tick **Lose the booking system's reply once** to see a retry that does not charge twice.

## Technical details

- Python 3.11, FastAPI, PostgreSQL 15 through psycopg with parameterised SQL.
- The agent is a LangGraph state machine: guardrail, plan, tools, write, reply. Every step records its result, tokens, cost and time.
- Models A, B and C are scripted stand-ins with fixed mistakes, so results repeat exactly. Their cost and latency are modelled. With `LLM_GATEWAY_URL` set to an OpenAI-compatible endpoint, a fourth, real model can be evaluated and used; its latency is measured and its results vary.
- Evaluations run on temporary tables seeded from the sample bookings, so guests' changes do not affect them.
- One Docker image with its own PostgreSQL. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL, covering the retry, the approval hold, the reply check, the injection and card number handling, and the gate.
- Not included: sign-in, a real property system, PHP or Java services, queues, gRPC.

```sh
docker build -t guest-messaging-agent-gate . && docker run -p 8080:8080 guest-messaging-agent-gate
```
