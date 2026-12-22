# Resident benefits move-in orchestrator

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A resident moves in, and internet, renters insurance, air filter delivery and pest control all have to be switched on by four outside providers. Any of them can be slow, down, or succeed without the reply arriving. The resident should hear back at once, get each service exactly once, and pay only for what works.

**Live:** https://resident-benefits-orchestrator-demo.tanglement.dev

## Try it (about 3 minutes)

1. Pick **Sync chain** with an internet outage and press **Run move-ins**. Requirements fail: duplicate activations, half-done move-ins, slow replies.
2. Switch to **Outbox** and run again. Same move-ins, same faults, every requirement passes.
3. Press **Measure scaling** to see where adding workers stops helping.
4. Read the trace of the hardest move-in, then the [decision records](docs/decisions.md).

## What it shows

- **A design decision you can measure.** Both designs run under identical faults and are checked against the same functional and non-functional requirements.
- **A small hexagonal core.** The domain rules have no I/O; providers and time sit behind two interfaces.
- **Reliability basics.** Outbox, stable idempotency keys, backoff, a circuit breaker per provider, and a person as the last resort.

## Technical details

TypeScript (strict) on Node 22 with no runtime dependencies. Providers and time are simulated: a virtual clock and seeded faults, so a run is repeatable and the figures are model figures, not production measurements. State is in memory.

```
src/domain      enrollment rules
src/app         ports, the two designs, the scenario and its checks
src/adapters    virtual clock and simulated providers
```

`npm test` runs the tests; `npm run build && npm start` serves the page on port 8080.
