# Assistant Release Studio

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A product-design prototype for an AI platform: the screens a commerce team uses to **configure, test, trust and ship** a shopping assistant across web and chat. The assistant answers shoppers from first question to checkout, so the design question is: how does a non-engineer know it is safe to turn on?

**Live demo:** https://assistant-release-studio-demo.tanglement.dev

## Try it (about three minutes)

1. **Configure:** read the settings. Returns policy is not connected, and three safety rules are off.
2. **Test:** pick "Can I send it back?". The assistant guesses; the panel beside it says why. Apply the offered fix.
3. **Trust:** fix the remaining failures from the list. Flag a reply as unhelpful and see it queued for review.
4. **Ship:** the release button unlocks only when every test passes.

## Design decisions

- **Settings are shopper-facing promises**, not model parameters, so the person who owns the store can own them.
- **Evidence sits beside the preview:** confidence, outcome, sources and the checks for this exact reply.
- **A failure comes with its fix.** It names the harm and changes one setting.
- **Release is a gate, not a toggle,** and it says what is missing.
- **The model may reword, never decide.** A rewrite that adds a figure or a promise is discarded and the UI says so.
- **Accessible by default:** real labels, visible focus, state shown in words as well as colour.

The store, products and shopper messages are invented. "Ship" is simulated.

## Technical details

TypeScript, React 18 and Express, bundled with esbuild.

| Path | Contents |
|---|---|
| `src/engine.ts` | Configuration, deterministic assistant behaviour, per-reply checks, fixes, release gate, rewrite guard |
| `src/app.ts` | `/health`, `/api/bootstrap`, `/api/scorecard`, `/api/rewrite` |
| `src/llm.ts` | Optional OpenAI-compatible gateway client (`LLM_GATEWAY_URL`) |
| `web/` | The four-step single-page app |
| `tests/core.test.ts` | Release gate, fixes, guard and API tests |

```
npm ci && npm test && npm run build && npm start
```

Without `LLM_GATEWAY_URL` everything works; "Reword with model" returns the checked reply and says the model is unavailable.
