# resident-benefits-orchestrator

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://resident-benefits-orchestrator.demo.tanglement.ai

![five requirements failing for the simple design during a provider outage](docs/screenshot.png)

When a resident moves in, internet, renters insurance, air filter delivery and pest control all have to be switched on by four outside providers. Any of them can be slow, down, or succeed without the reply arriving. The resident should hear back at once, get each service once, and pay only for what works. This demo compares two ways of doing that. The providers and figures are invented.

## Try it

1. Leave **Design** on **Sync chain** and **Provider outage (45 s)** on **internet**, then press **Run move-ins**. Five requirements fail, including services activated twice and move-ins left half done.
2. Change **Design** to **Outbox: accept, then workers activate** and press **Run move-ins** again. Same move-ins, same faults, every requirement passes.
3. Press **Measure scaling**. Time to ready falls as workers are added, then levels off.
4. Read **4. Trace of the hardest move-in**, then follow **Architecture decisions and diagram**.

## Why it is built this way

- The move-in and one outbox row per service are saved together, then answered. The reply no longer waits for any provider.
- Each move-in and service has one stable idempotency key, so retrying after a lost reply is safe.
- Backoff and a circuit breaker per provider stop one outage from using up the workers the others need.
- The domain rules have no I/O. Providers and time sit behind two interfaces, so a test can run the same faults twice.

More in [docs/decisions.md](docs/decisions.md).

## Technical details

- TypeScript (strict) on Node.js 22 with no runtime dependencies.
- `src/domain` holds the enrollment rules, `src/app` the two designs and their checks, `src/adapters` the virtual clock and simulated providers.
- Faults are seeded, so a run repeats. The times shown come from the model, not from a production system.
- Tests cover both designs under faults, a provider that never recovers, late failures, scaling, repeatability and input limits.
- Not included: a real database, queue or provider, and sign-in. State is in memory.

```sh
docker build -t resident-benefits-orchestrator . && docker run -p 8080:8080 resident-benefits-orchestrator
```
