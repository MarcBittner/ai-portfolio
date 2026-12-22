# marketing-analytics-agent-eval-ts

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://marketing-analytics-agent-eval-ts-demo.tanglement.dev

![a marketing question answered after the first model plan was rejected](docs/screenshot.png)

A marketing team wants to ask about customers, revenue and campaigns in plain English without getting a confident wrong number. Here a model only proposes a query plan, code checks and runs it, and a test bench decides whether a cheaper model is safe to use. The customer data is invented.

## Try it
1. Press **Clean question**. The first model drops the opted-in filter and is rejected; the next one answers.
2. Press **Filtered question**, untick **escalate to a stronger model when checks fail** and press **Ask**. No answer is given, and the table shows why the plan was rejected.
3. Press **Ambiguous question**: the agent asks which metric you mean. Press **Refused question**: it is stopped before any model is called.
4. Press **Run the bench**. Four models are scored, including plans that pass every check and are still wrong.
5. Read the last line: **Promote mid-balanced-v2 over mid-balanced: BLOCKED**, because the cheaper model is silently wrong more often.

## Why it is built this way
- The model never writes SQL. It returns a small plan, and anything off the allow list is rejected, not repaired.
- A valid plan can still miss something the question said, so a second check compares the two.
- Each result is computed by two different code paths.
- A swapped metric gets past every check. That is why the bench counts silent errors before a model is promoted.

## Technical details
- TypeScript on Node 22 with no runtime dependencies.
- `src/plan.ts` (validator), `engine.ts` (both query paths), `question.ts` (input guard and label source), `models.ts` (candidates), `pipeline.ts` (run and trace), `evals.ts` (cases, scoring, gate).
- The four models are simulated with fixed error rates, so results repeat and no key is needed. A real model plugs in at `Candidate.plan` in `src/models.ts`.
- Tests (`npm test`) cover the validator, agreement of the two paths, refusals, escalation and the promotion gate.
- Not included: a real model or warehouse, sign-in.

```sh
cd projects/marketing-analytics-agent-eval-ts && docker build -t marketing-analytics-agent-eval-ts . && docker run -p 8080:8080 marketing-analytics-agent-eval-ts
```
