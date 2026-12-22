# assistant-release-studio

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://assistant-release-studio-demo.tanglement.dev

![a shopper question, the reply, and why the assistant said it](docs/screenshot.png)

A shop owner wants an assistant to answer shoppers, but cannot tell whether it is safe to turn on. This prototype gives a team that is not made of engineers the screens to set the assistant up, try it, see why it said something, fix what fails and release it. The store, products and shopper messages are invented.

## Try it
1. Press **2. Test**. Under **Shopper says** pick **Can I send it back if it doesn't fit?** The assistant guesses, and **Why it said this** shows low confidence and two failed checks.
2. Press **Connect the returns source**, then **Show sources with answers**. The reply now gives the real policy and names its source.
3. Press **3. Trust**. Press **Hand refunds to a person**, then **Block unapproved discounts**. All 6 tests pass.
4. Press **4. Ship**, then **Ship to 10% of shoppers**. The release is simulated; nothing leaves the page.

## Why it is built this way
- **Settings are promises to shoppers, not model parameters,** so the person who owns the store can own them.
- **A failure comes with its fix.** It names the harm and changes one setting.
- **Release is a gate, not a switch.** The button stays off until every test passes and says what is missing.
- **The model may reword, never decide.** A rewrite that adds a figure or a promise is thrown away and the screen says so.

## Technical details
- TypeScript, React 18 and Express, bundled with esbuild.
- `src/engine.ts` holds the settings, the assistant's rule-based behaviour, the per-reply checks, the fixes, the release gate and the rewrite guard. `src/app.ts` serves the API, `web/` the four-step page.
- **Reword with model** calls an OpenAI-compatible endpoint set by `LLM_GATEWAY_URL`. Without it you get the checked reply and a note that the model is unavailable.
- Tests cover the release gate, the fixes, the rewrite guard and the API.
- Not included: a real assistant or store connection, sign-in, saved settings.

```sh
docker build -t assistant-release-studio . && docker run -p 8080:8080 assistant-release-studio
```
