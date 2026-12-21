# shift-dispatch-fill-rate-lab

Hourly work is sold one shift at a time, and every shift has to be filled by a worker who says yes and then turns up. This demo is a one-day simulation of that marketplace: 400 workers, 260 shifts, workers who answer offers differently depending on distance, pay and how many offers they have already had. You tune the dispatch algorithm, see the fill rate against a plain "offer the nearest six at once" baseline, and put the change through a technical review before it can go live.

**Live demo:** https://shift-dispatch-fill-rate-lab-demo.tanglement.dev

## Try it (about 3 minutes)

1. Press **Run experiment** with the defaults (3 workers per wave, 3 waves, reliability weight 0.6, cap 4 offers per worker). The result table shows fill rate, no-show rate, offers per covered shift and the most offers any one worker received, next to the baseline.
2. Read the **Technical review**. Four guardrails each pass or fail on the experiment's own numbers, including an average over 8 other markets so one lucky seed cannot carry the change.
3. Press **Promote to production**. The live configuration at the bottom changes and the decision is logged.
4. Move **Offer cap per worker** to 12 and **Workers per wave** to 8, run again and try to promote. The review fails (workers get too many offers), the promotion is refused and the refusal is logged with its reasons.

## What is real and what is simulated

- Real: the dispatch ranking, the wave logic, the guardrail review, the promote-or-reject flow and the Node.js service around them.
- Simulated: the workers, shifts, acceptance behaviour and no-shows. They are generated from a seed, and a worker's answer to an offer is a fixed function of (seed, shift, worker), so the baseline and the tuned run face identical behaviour. The numbers show how the method compares inside this model, not what any real marketplace would see.
- Not included: React Native, MongoDB and a cloud backend. State is kept in memory in document-shaped collections (experiments, decisions, production) and is rebuilt when the service restarts.

## Why it is built this way

- Ranking offers by acceptance chance weighted by reliability, in small waves, reaches the same or better coverage with fewer offers than broadcasting to many people at once.
- A cap on offers per worker keeps one good worker from being flooded; the model lowers a worker's acceptance chance with each recent offer, so over-offering also hurts fill rate.
- A change that raises fill rate can still make things worse elsewhere (more no-shows, more notification load), so promotion goes through explicit guardrails, and each decision is stored with its reasons.

## Run locally

```bash
cd projects/shift-dispatch-fill-rate-lab
npm test
npm start    # http://localhost:8080
```

## Technical details

- Node.js 22, ES modules, no runtime dependencies; tests use `node --test`.
- Endpoints: `GET /`, `GET /health`, `GET /api/state`, `POST /api/experiments` (`waveSize`, `waves`, `reliabilityWeight`, `offerCap`, `seed`, all clamped), `POST /api/promote` (`id`).
- Acceptance model: `min(0.95, eagerness x 1.6 x exp(-km/9) x payFactor x 0.82^offersToday)`.
- Dispatch: candidates are workers with the shift's skill, no clash at the start hour and under the offer cap; ranked by acceptance chance x (1 - w + w x 1.4 x reliability); offered in waves; the first acceptor takes the shift and then shows with probability equal to their reliability.
- Container: multi-stage Dockerfile that runs the tests, then ships `src/` only; listens on `$PORT`.
