# agent-harness-design-studio

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://agent-harness-design-studio-demo.tanglement.dev

![agent configuration screen with the flow and steering controls](docs/screenshot.png)

Teams that run AI customer service agents need to change how the agent behaves, check that the change helped, and keep every screen consistent. This is a working design prototype of those tools: a steering screen, an evaluation review, a shared component library and a check for screens built without a designer. All conversations, customers and traces are invented.

## Try it

1. On **Configure & steer**, press **Raise to 72%** and then **Autonomous**. The flow redraws, a **Steering warning** names what is now unsafe, and **Pending change** shows a before and after diff. **Save version** adds it to **Version history**.
2. Press **Reset to baseline**, open **Evaluate** and press **Run eval**. Six traces are scored on resolution, escalation, policy and tone: 19 of 24 checks pass.
3. Press **Apply suggested steering change**. The next version is saved, the eval runs again and 24 of 24 checks pass. Press **Pass** or **Fail** on a trace and the reviewed count moves.
4. Open **Prototype & review**, pick **Escalation review queue** and press **Build prototype**. You get a screen made only from library components.
5. In the panel with the AI-built screen, press **Run library review**: 12 findings by named rule, 10 of 100 checks. Press **Fix with library components** and it reaches 100 of 100.

## Why it is built this way

- Eval scoring, steering effects and screen review run in code, so every visitor sees the same result and a model never decides whether a check passed. The cost: these are explicit rules, not measured model behaviour.
- Every change is a diff before it is a version, because a steering change is what customers receive.
- The prototype builder can only use library components, so a prototype cannot drift from the design system.
- Status is always shown as text and colour, never colour alone.

## Technical details

- TypeScript, Node.js with Express, React, built with esbuild into one container.
- `src/harness.ts` steering and diffs, `src/evals.ts` traces and scoring, `src/library.ts` tokens, components and screen rules, `src/prototype.ts` the composer, `src/app.ts` the API, `web/` the single page app.
- `npm test` covers flow rules, diffs, scoring, contrast, the screen rules and the composer. `npm run eval` checks the suggestion, the sample briefs and the screen fix. Both run without a model.
- **Suggest copy with model** uses an OpenAI-compatible endpoint set in `LLM_GATEWAY_URL`. Without it, or when the reply fails the check, the rules write the copy and the screen says so.
- Not included: sign-in, a database, real conversation data, keyboard and ARIA checks in the screen review.

```sh
docker build -t agent-harness-design-studio . && docker run -p 8080:8080 agent-harness-design-studio
```
