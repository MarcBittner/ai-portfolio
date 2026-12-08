# phone-request-concierge

An older adult phones in a plain request: "I need a ride to Riverside Clinic tomorrow morning at 9am, pick me up from home." This demo turns that call into a booked service and keeps the booking reliable when a provider fails.

1. **Read the call.** Rules pull out the service, time, address, destination and special needs (wheelchair, walker, oxygen, hearing). A small shared model may fill a gap the rules left, but only with words that actually appear in the call.
2. **Ask, never guess.** If the time or address is missing, the caller is asked and nothing is booked.
3. **Book with failover.** A dispatcher tries up to three attempts, skips providers whose circuit breaker is open, sends wheelchair rides only to wheelchair vans, and hands the request to a person when every attempt fails.
4. **Check the reliability goal.** A simulated day of 400 requests, with one ride provider down for three hours, compares one attempt on one provider with retry plus failover. The goal is 99% booked.
5. **Safety first.** A call that mentions a fall or chest pain is never auto-booked: a person calls back and 911 is offered.

The same service is exposed over REST and GraphQL, so it can be driven by a script as well as by the page.

**Live:** https://phone-request-concierge.demo.tanglement.ai

## Try it (about three minutes)

1. Open the page. The first call (ride to a clinic) is loaded. Press **Book it**. Every field shows how it was found (`rules` or `model`) and the dispatcher books a provider.
2. Tick **Rides A** on the provider board and press **Book it** again. The first attempt fails and the booking moves to the next van.
3. Pick **Wheelchair ride**, **Ride, no time given** and **Ride, time said in words**. The first books only a wheelchair van; the second asks the caller a question instead of booking; in the third the small model supplies the time in the caller's own words, and the page marks that field `model`. If the gateway cannot answer, the call shows the question instead and says the model was unavailable. The model tier that answered is shown, and a small CPU model is labelled as such.
4. Pick **Fall (safety path)** and **Instructions inside the call**: the first goes to a person, the second ignores the order to waive a charge and books the ride that was asked for.
5. Press **Run the day** to see the reliability table and the code-written facts and, below them, the model's own phrasing (labelled with its tier). If the model's text is cut off or uses a number the code did not compute, it is rejected and the page says why. With the small CPU model this happens often; that is the gate working.
6. Open **API** to run a GraphQL booking, and **Eval** for per-field results and the gates.

## Why it is built this way

- **Code decides, the model assists.** The model can fill a gap in what was understood; code checks that each value appears in the call and that the service is one we offer. The dispatcher, the circuit breaker and the reliability numbers are plain tested code.
- **Reliability is measured.** Failover, retries and escalation are judged on a seeded simulation with a goal and a regression gate, not asserted.
- **Offline first.** Everything but the model's gap-filling and the note's phrasing runs without a model, so tests and the eval reproduce to the digit.

## Technical details

- Node 20, TypeScript (strict), `graphql` for the GraphQL endpoint, plain `node:http` for REST, no database. The store is an in-memory map keyed by call id; a repeated call id returns the first result (idempotent). A real deployment would put that behind a MySQL repository; this demo does not include one.
- `src/extract.ts`: rule extractor, required-field check per service, model gap-fill with grounding validation (`grounded`).
- `src/dispatch.ts`: eligibility (wheelchair capability), up to 3 attempts, 2 simulated minutes per failed attempt, circuit breaker opening after 3 consecutive failures for 20 minutes, escalation to a person.
- `src/sim.ts`: seeded PRNG (mulberry32), 400 requests over 720 minutes, one provider fully down from minute 200 to 380, 3% base failure per attempt.
- `src/monitor.ts`: reliability verdict, model-phrased note accepted only if it is a finished sentence and every number it uses is in the computed set. Wording is not verified, so the code-written facts are always shown beside it.
- `src/graphql.ts`: `calls`, `call(id)`, `reliability(policy)`, `submitCall` (mutation).
- Eval (`npm run eval`): 13 hand-labelled calls written for this demo; rules only. All fields are 90% or better; the "half past nine" call is a deliberate miss for the time field. Because the labels and the rules were written by the same author, this measures regressions, not generalisation. The model path is not scored.
- The simulation is synthetic: it shows the policy works against the stated failure model, not that any real provider behaves this way.
- Model calls go through the shared gateway (`LLM_GATEWAY_URL`), `max_tokens` 60, identical guided prompts so answers come from the gateway cache. A busy or rate-limited gateway falls back to the code-only result and says so.
- Run: `npm ci && npm test && npm run eval && npm start` (port from `$PORT`, default 8080). Container: `Dockerfile`, non-root, `GET /health`, 160 MB.
- Endpoints: `GET /health`, `GET /api/state`, `POST /api/calls`, `GET /api/calls`, `POST /api/reliability`, `GET /api/eval`, `POST /graphql`.
