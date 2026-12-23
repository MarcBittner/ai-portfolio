# leave-pay-plan

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://leave-pay-plan-demo.tanglement.dev

![leave plan screen](docs/screenshot.png)

Someone about to go on leave has to piece together federal law, a state program and company policy to learn two things: is my job held, and what will I be paid. This demo gives one answer, week by week, with what to send and by when. It also shows how the team behind it can change a rule without surprising anyone. The people, states and company policy are invented, and nothing here is legal advice.

## Try it

1. Read the headline: **16 weeks away: your job is protected for 12, you are paid for 12, about $20,800 before tax.**
2. Under **Why are you going on leave?** choose **My own health** and press **Show my plan**. The job is now protected for 13 weeks and the first week is unpaid.
3. Press **Release a rule change**, set **Cedar: paid weeks for own health** to 10 and press **Check who is affected**. 3 of 27 sample cases change and all 3 get less.
4. Press **Publish change**. It refuses. Type a **Sign-off note** of at least 10 characters and press **Publish change** again to publish version 2.
5. Press **Plan my leave**, then **Show my plan**. You are now paid for 10 weeks. Go back and press **Reset rules** to start over.

## Why it is built this way

- One plain function turns the rules and a person's answers into the plan, so every number can be traced to a rule shown on screen.
- Cases the rules cannot settle, such as hours close to the limit or weeks without protection, are sent to a person instead of answered with false confidence.
- A rule change is run against sample cases before it goes live. Policy and legal reviewers see who is affected, not a code diff.
- A change that gives anyone less cannot be published without a written sign-off. The server enforces this, not the screen.

## Technical details

- TypeScript throughout: a small Node 22 HTTP server and a React 18 page built with Vite, one Docker image.
- The planning rules (`src/plan.ts`) and the change comparison (`src/release.ts`) have no framework code.
- Federal thresholds are a simplified reading of family and medical leave law. Both state programs and the company policy are made up.
- Published rules are kept in memory and shared by all visitors. A restart returns to version 1.
- Tests: Vitest for pay stacking, the waiting week, eligibility, input checks and the sign-off rule, run in CI.
- Not included: sign-in, filing claims, intermittent leave, holidays, tax.

```sh
docker build -t leave-pay-plan . && docker run -p 8080:8080 leave-pay-plan
```
