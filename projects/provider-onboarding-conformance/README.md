# provider-onboarding-conformance

![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg) ![FastAPI](https://img.shields.io/badge/FastAPI-API%20%2B%20SPA-009688.svg) ![Tests](https://img.shields.io/badge/tests-pytest-brightgreen.svg)

**Live:** https://provider-onboarding-conformance.demo.tanglement.ai

A workbench for the supply side of a model router: taking a new inference provider live on launch day. Paste a provider's spec, and the app proves whether it really speaks the OpenAI wire format, absorbs the differences in an adapter, builds a capability matrix, and only then lets it join the routing fleet. From there, routing, health checks and quality benchmarks run without a person in the loop.

![A request falls back after the winning provider is broken](docs/screenshot.png)

## Try it (about three minutes)

1. Open the live link and press **Run conformance suite**. The pasted provider already passes the basics but differs from the standard in eight ways: tool arguments come back as an object, the stream has no `[DONE]` line, reasoning text sits in another field, the context window is overstated, and so on. Each check shows the raw result, the result after the adapter, and the evidence.
2. Press **Variant: tools claimed but ignored**, then run the suite again. The provider declares tool calling but answers in plain text. No adapter can fix that, so it becomes a launch blocker and **Go live** stays disabled. Remove the variant (reload) to continue.
3. Press **Go live**. In section 3 pick **1. Summarise a ticket** and **Send**. The decision log shows every candidate with its score, estimated cost and latency, and why the others were excluded.
4. Press **Break <winner> (outage) and resend**. The first attempt fails with a 503, the router falls back, and the log records both attempts. Press **Replay** on the log row: the recorded choice is recomputed from the snapshot of the fleet taken at that moment and matches.
5. Under section 2 press **Run probe round** twice. The broken endpoint is hidden automatically, and the app writes a regression test from the incident. Heal it and probe twice more: it restores itself.
6. Send **Policy: secret in prompt** and **Policy: embargoed model, public key**. Both are blocked before any provider is called, with the rule named. **Embargoed model, partner preview key** is served.
7. Section 4 shows savings against always using the most expensive eligible endpoint, and the benchmark table. **Test the real gateway (live)** runs the same suite against the shared LLM gateway over HTTP, and **Launch brief** asks a model to write the summary.

## Why it is built this way

- **Conformance is a measurement, not a document review.** Every check sends a real request and records what came back. A check that cannot reach the provider says "inconclusive", never "pass".
- **Fix the difference once, in an adapter.** Each failing check maps to one named fix. The suite then runs again through the adapter, so "fixed" means a second measurement passed.
- **Declared is not the same as verified.** Capabilities come from what the probes observed. Declaring tool calling and ignoring it blocks the launch; a context window larger than the one enforced is found by binary search and corrected.
- **Silent degradation is the dangerous failure.** A provider that returns 200 with worse answers is caught by a fixed benchmark compared against its own baseline, then hidden, and later restored, without a person.
- **Routing is a pure function.** Policy and ranking take a request and a fleet snapshot and return a decision, so a logged decision can be replayed, and the savings figures are sums over the log.
- **Code decides, the model narrates.** The launch brief is written by a model, but every check id it cites is verified against the report. Output that cites an unknown id, or nothing, is thrown away and a template is shown, labelled as such.
- **Labelled honestly.** The providers are simulated and deterministic: they reproduce real quirks, but their speed, price and quality numbers are invented. One endpoint (`commons/free`) is a real model behind the shared gateway; the page shows which tier answered, and the offline tier is labelled as offline.

## Run it locally

```bash
cd projects/provider-onboarding-conformance
pip install -e ".[dev]"
PYTHONPATH=src uvicorn provider_onboarding.api:app --port 8080   # http://127.0.0.1:8080
pytest -q
```

Set `LLM_GATEWAY_URL` to enable the real-model endpoint and the model-written brief.

## Technical details

- **Stack:** Python 3.11, FastAPI, stdlib `urllib` for upstream calls, a single static page. State is in memory, one sandbox per browser session (up to 200 kept); nothing is written to disk. Container: non-root, read-only root filesystem, 256 MB.
- **Simulated providers** (`sim.py`): a spec (models, declared capabilities, price per million tokens, latency, quality, context window enforced vs declared, quirks) drives an in-process OpenAI-shaped endpoint. Ten quirks are modelled; the benchmark is 20 generated arithmetic prompts, each with a difficulty, and a provider answers correctly when its quality is at least the difficulty (a degraded provider loses 0.3), so scores are deterministic and monotone in quality.
- **Suite** (`checks.py`): chat shape, response id, usage, usage total, finish reason, error object, SSE streaming and `[DONE]`, tool call and JSON-string arguments, reasoning field, cached tokens, context limit (binary search for the largest accepted prompt), latency. Capabilities that are not declared are skipped.
- **Adapter** (`targets.py`): ten normalising fixes applied on both the plain and the streaming path, including estimated usage (marked `estimated`) and SSE emulation for upstreams that ignore `stream`.
- **Lifecycle** (`workbench.py`): a probe round runs a health request, the benchmark and a latency check. Two consecutive bad rounds hide an endpoint (HTTP failure, benchmark more than 0.15 below baseline, or latency over 2.5x declared); two clean rounds restore it, with a `restoring` state between. Each hide emits a regression test built from the failing probe.
- **Router** (`router.py`): ordered policy rules (secret-shaped string in the prompt; embargoed model without a preview key; no eligible endpoint), then exclusions (state, tool support, ZDR, context window), then min-max scoring: `price`, `latency` or `quality` alone, or `balanced` = 0.4 quality + 0.3 latency + 0.3 cost. Up to three attempts in rank order. Each decision stores inputs, fleet snapshot, candidates, attempts, cost and the baseline cost, which is what replay and analytics read.
- **Live target:** `HttpTarget` probes the shared gateway with the visitor's address as `x-visitor-id`. It is chat-only, so streaming is emulated by the adapter, usage is estimated, and tool calling shows as a blocker. Context probing and the benchmark are skipped on live targets to protect the shared quota.
- **Tests (`pytest -q`, 50):** each quirk detected and fixed; unfixable tools blocker; context probe; spec validation; live target against a local stub gateway and an unreachable one; router policy, exclusions and determinism; fallback, hide/restore, replay, analytics equal to the log, launch gating, session isolation; brief citation and verdict checks.
- **Deploy contract:** `GET /health`, `$PORT`, `oracle.conf` (256 MB, 0.5 CPU).
