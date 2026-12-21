# marketing-analytics-agent-eval-ts

**A TypeScript data agent for marketing analytics, plus a bench that decides which LLM may run it.** Ask about customers, revenue or campaign conversion in plain English. A model proposes a structured query plan; code checks the plan, runs it, recomputes it with a second code path, and writes the answer sentence itself. A separate bench scores four model candidates on 24 labelled questions and blocks a cheaper model that would quietly get answers wrong.

**Live demo:** https://marketing-analytics-agent-eval-ts-demo.tanglement.dev

## Try it (about 3 minutes)

1. Press **Clean question**. The agent answers "how many opted-in customers per region". Below the answer you see which model was tried, what each check said, and the time per stage.
2. Press **Filtered question** with "start with model" set to `small-fast`. The cheap model often drops the "opted-in" or "north" filter. The coverage check notices the plan does not match the question, rejects it, and the next model answers. Untick "escalate" to see the rejection on its own.
3. Press **Ambiguous question** ("How are we doing?"). The agent asks which metric you mean instead of guessing. **Refused question** (asks for email addresses) is stopped before any model is called.
4. Press **Run the bench**. Four models are scored per question class: correct, rejected as invalid, rejected by coverage, and silently wrong (a wrong plan that passes every check, the dangerous case).
5. Read the gate line: `mid-balanced-v2` is cheaper than the incumbent but swaps average order value and revenue more often, so promotion is blocked with the reasons listed.

## What is real and what is simulated

- Real: the TypeScript service, the plan allow-list validator, the two independent execution paths, the coverage check, the escalation ladder, the eval runner and the promotion gate. All run in the demo with no network.
- Simulated: the four models. Each is a fixed, reproducible error profile (a share of dropped filters, invented columns and swapped metrics), so the bench gives the same numbers every run and tests do not need an API key. The data is a seeded synthetic warehouse of 900 customers; there is no real person data.
- To use a real model, implement the `Candidate.plan` function in `src/models.ts` to call your provider and return the plan JSON. Everything after that line is unchanged, because model output is only ever treated as untrusted input to the validator.

## Why it is built this way

- A model never writes SQL here. It returns a small plan, and anything not on the allow-list (unknown column, unknown filter, channel grouping on revenue) is rejected, not repaired.
- A plan can be valid and still wrong. The coverage check catches a plan that ignores something the question said. A swapped metric is the case checks cannot see, which is why the bench exists and why its gate counts silent errors.
- The second execution path groups in a different order from the first, so a bug shared by both is unlikely.
- Cheapest-first escalation: small, then mid, then large, stopping at the first plan that passes every check. The bench reports the routed accuracy and average cost next to each model.

## Technical details

- Node 22, TypeScript run directly by the runtime (type stripping), no runtime dependencies; `tsc` is only used for the type check.
- `src/plan.ts` validator · `src/engine.ts` both execution paths · `src/question.ts` input guard and reference reading used as the label source · `src/models.ts` candidates · `src/pipeline.ts` the run and trace · `src/evals.ts` cases, scoring and gate · `src/server.ts` and `src/ui.ts` the service and page.
- API: `POST /api/ask {question, model?, escalate?}`, `GET /api/eval?candidate=`, `GET /api/models`, `GET /api/cases`, `GET /health`.
- Run: `npm install && npm test && npm start` (port 8080).
