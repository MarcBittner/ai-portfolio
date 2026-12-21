# Agent Harness Design Studio

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A working prototype of the Agent Harness design surface: the flows, interaction design and visual design for the tools teams use to configure, steer and evaluate AI agents, on one shared design library. It covers the three jobs a product designer on an AI agent platform owns: end-to-end Harness flows and interface craft, the shared design library, and fast working prototypes that hold AI-built UI to the same bar.

**Live demo:** https://agent-harness-design-studio-demo.tanglement.dev

All conversations, customers and traces are synthetic.

## Try it in three minutes

1. **Configure and steer.** On *Configure & steer*, the flow shows where the agent listens, which tools it may call, where the steering gate sits and what lands in human handoff. Press **Raise to 72%** or **Lower to 50%**, switch autonomy to **Autonomous**, turn **Policy check** on or off: the flow redraws and a warning callout names any conflict (for example, autonomous mode skipping approval on refunds). The pending change is shown as a before/after diff; **Save version** records it with the diff in the version history.
2. **Evaluate and close the loop.** On *Evaluate*, press **Run eval**. Six synthetic traces are scored on four rubrics: resolution, escalation, policy and tone. The scorecard shows each rubric separately, so a strong average cannot hide a policy gap. The failing checks name the steering value that caused them, and **Apply suggested steering change** shows the diff, saves the next version and re-runs: the score climbs from 19 of 24 checks to 24 of 24. Then mark a trace **Pass** or **Fail** and add a reviewer note; the review progress updates.
3. **Design library.** On *Design library*, every token pair is checked for contrast (all clear 4.5:1 or 7:1). The eleven components render live from the same definitions the product and prototypes import, each with when to use it, what to avoid, anatomy, states, an accessibility note and a usage snippet. Six patterns encode the review norms, such as *diff before save* and *status is never color alone*.
4. **Prototype from the library.** On *Prototype & review*, pick a brief (for example **Escalation review queue**) and press **Build prototype**. The composer returns a working prototype built only from the design library, with the components and patterns it used and the design rationale. **Suggest copy with model** asks the shared gateway for a title and helper line; the page says plainly whether a model answered or the offline rules did, and it rejects copy that invents numbers.
5. **Review an AI-built screen.** The right-hand panel holds a screen built with AI tooling without a designer: an off-token yellow chip, a raw card, a button with no focus state, an unlabelled status and two missing screen states. **Run library review** lists 12 findings by named rule with a concrete fix (score 10 of 100). **Fix with library components** shows the corrected screen, the replacements and the compliant component definitions, and the score reaches 100.

## Why it is built this way

| Choice | Why | What it costs |
|---|---|---|
| Steering, eval scoring and library review run in code | A demo of configuration tools has to behave predictably for every visitor; a model should not decide whether a rubric passed | Rules are explicit heuristics, not measured model behaviour |
| The eval simulates how each steering value changes each trace | The failing check can name the exact control to change, and applying the suggestion really re-scores | Six traces cannot cover a whole agent's behaviour |
| Every change is a diff before it is a version | A steering change is what a brand ships to customers; the diff is where the team sees the risk | One extra click before saving |
| The prototype composer only emits library components | A prototype that invents its own styles proves the wrong thing and drifts from the library | Prototypes are compositions of existing parts, not free-form artboards |
| Screen review names a rule and a replacement for each finding | Teams building UI without a designer need a quality bar they can run themselves | The lint checks structure and tokens, not taste |
| Model copy is optional and labelled | The design work must work with or without a gateway; the page never hides when the rules answered | The rules copy is plainer than model copy |
| Status is always text plus color | Eval status decides whether an agent ships; it has to survive grayscale and color blindness | Pills are slightly wider |

## What I would change next

- Persist steering versions, reviewer decisions and prototype specs in Postgres with who changed what, and let two reviewers compare notes on the same trace.
- Let the prototype composer emit a runnable multi-screen flow instead of one composed screen, and export the component tree as JSX that matches the library snippets.
- Feed real conversation traces and measured eval results in place of the synthetic fixtures, and calibrate the rubric weights with reviewers.
- Extend the screen review to keyboard order, ARIA roles and responsive breakpoints, not only tokens, components and states.

## Run it

```bash
npm ci
npm run build && npm start   # http://localhost:8080
npm test
npm run eval                 # steering suggestion, prototype composition and screen review checks
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to switch on the copy assist. Without it the rules write the copy and the page says so.

## Technical details

TypeScript, Node.js with Express, React, built with esbuild into one container.

| File | What it does |
|---|---|
| `src/harness.ts` | Steering configuration, tools, validation, flow derivation and before/after diffs |
| `src/evals.ts` | Six synthetic traces, deterministic steering simulation, four rubric checks per trace, scorecard, suggested steering change and projected score |
| `src/library.ts` | Design tokens, WCAG contrast maths, eleven component specs, six patterns, screen lint rules, automatic library fix and the AI-built sample screen |
| `src/prototype.ts` | Brief-to-prototype composer (library components only), sample briefs and guarded model copy assist |
| `src/llm.ts` | Optional shared-gateway client (OpenAI-compatible chat completions) |
| `src/app.ts` | Express API: `/health`, `/api/bootstrap`, `/api/flow`, `/api/eval`, `/api/prototype`, `/api/copy`, `/api/review`, `/api/review/fix` |
| `web/` | React single-page app: the four guided steps, rendered with the same components and tokens the library documents |
| `tests/core.test.ts` | 15 tests: flow rules, diffs, eval scoring, suggestion improvement and limits, contrast floor, lint rules and fix, prototype composition, copy guard |
| `src/eval.ts` | `npm run eval`: baseline versus suggested steering, every sample brief composes library-only parts, sample screen review reaches 100 after fix |
