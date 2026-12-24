# assistant-rollout-console

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

The internal tool a small product team needs when it adds an AI assistant to a consumer app. A trip-planning app gets an assistant card; the console decides which users see it, halts it by itself when answers get slow, and refuses an API change that would break an installed client. It shows three things: the user-facing screen, the internal tooling behind it, and the checks that keep it secure and fast.

**Live:** https://assistant-rollout-console-demo.tanglement.ai. The app, the users and the numbers are invented; the logic is real.

## Try it in three minutes

1. **The app.** Leave the user as `user-1` and press *Check access*. The assistant card shows only for users inside the rollout (10% at start). Ask "What if it rains?". Then paste an email address or phone number into a question: the page shows what was removed and what the model actually saw.
2. **Rollout console.** Set the rollout to 100% and apply. Press *Add 2 s model delay*, go back to the app and ask questions. At the fifth answer, counting those from step 1, the feature halts itself and the assistant card closes: p95 latency is over the 1,500 ms budget. The audit log records the halt as made by the guardrail. Press *Kill switch* once to clear the halt.
3. **API contract.** Open the third tab and press *Check the change*. The proposed schema drops `Viewer.bucket`, retypes `Flag.percent` and adds a field. The check lists the first two as breaking and the third as safe.

If a shared model is configured and busy, the page says so and shows the offline answer; every answer is labelled with where it came from. The 2 s delay is simulated: it is added to the measured time so the guardrail can be shown without waiting, and the page says so.

## Why it is built this way

A feature that talks to a model can fail in ways a normal feature does not: it can be slow, it can see data it should not, and the client that calls it is already installed on phones. So each risk has a small, separate control: a stable percentage bucket per user (raising the rollout only ever adds users), a latency guardrail that acts without a person, redaction before any text leaves the server, a rate limit per visitor, and a schema check that runs before a change ships. One GraphQL call serves the screen; the console uses the same API, so there is no second backend to keep in step.

## Technical details

- Python 3.11, FastAPI, `graphql-core` (schema built from SDL, resolvers attached), one static page in plain JavaScript, no database. State is in memory and shared by all visitors. `POST /api/reset` restores it. Container: `Dockerfile`, listens on `$PORT`, `GET /health`, 128 MB.
- `flags.py`: bucket = first 4 bytes of SHA-256 of `flag:user` modulo 100; enabled when bucket is under the percentage. p95 over the last 20 answers, evaluated after at least 5; over budget sets `halted` and writes an audit entry. The kill switch and guardrail are checked before the bucket.
- `guard.py`: redacts emails, card-like numbers and phone numbers, caps input at 400 characters, sliding-window limiter of 20 questions per minute per visitor.
- `contract.py`: compares two schemas with `graphql-core`. Breaking: removed type, field, argument or enum value; changed type; a new required argument or required input field. Safe: additions.
- `assistant.py`: calls the shared gateway when `LLM_GATEWAY_URL` is set, otherwise answers from a small keyword table and says so.
- Responses carry a strict `Content-Security-Policy`, `X-Frame-Options: DENY`, `nosniff`, `no-referrer` and `no-store`.
- Run it: `./run.sh setup`, `./run.sh serve`, `./run.sh test`.
