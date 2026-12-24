# Leave and Pay Plan

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://leave-pay-plan-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

Someone about to go on leave has to piece together federal law, a state program and company
policy to learn two things: is my job held, and what will I be paid? This app gives one
answer, week by week, with what to send and by when. A second screen shows the policy team
which sample cases change before a rule does.

**Live demo: [leave-pay-plan-demo.tanglement.dev](https://leave-pay-plan-demo.tanglement.dev)**

The people, both states and the company policy are invented. Nothing here is legal advice.

![A 16 week leave, with weeks protected, weeks paid, dates and a week by week table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leave-pay-plan/docs/main.webp)

## Try it

1. All visitors share the rules, so start clean: press **Release a rule change**, **Reset rules**, **Plan my leave**, then **Show my plan**. The headline says a 16 week leave for a new child has 12 weeks of job protection and 12 weeks of pay, about $20,800 before tax.
2. Under **Why are you going on leave?** choose **My own health** and press **Show my plan**. The job is now protected for 13 weeks, and the first week is unpaid.
3. Press **Release a rule change**, set **Cedar: paid weeks for own health** to 10 and press **Check who is affected**. It finds that 3 of 27 sample cases change, and all 3 get less.
4. Press **Publish change**. It refuses. Fill in the **Sign-off note** with at least 10 characters and press **Publish change** again. Version 2 is live.
5. Press **Plan my leave**, then **Show my plan**. You are now paid for 10 weeks, not 12. **Reset rules**, on the other screen, puts version 1 back.

## Screens

| Screen | What it does |
|---|---|
| Plan my leave | Eight questions, then a headline, the reasons, who to tell and by when, and each week's protection and pay |
| Release a rule change | Four rules to edit, the sample cases that change, a sign-off, and the list of published versions |

## Why it is built this way

- **The plan gives its reasons.** One plain function turns the rules and the answers into the plan. The screen lists the reasons for the weeks and the pay, and the rules version it used. The due dates are fixed day counts in the code, shown without a reason.
- **Unclear cases get a warning.** Hours within 60 of the federal limit, or a week without job protection, add a notice that a person should look. The full answer stays on the screen, and the app contacts no one.
- **A rule change is tried before it is live.** The old and new rules both run on 27 sample cases, so a reviewer sees which of them change, not a code diff.
- **A loss in a sample case needs a sign-off.** If one of the 27 gets less pay or protection, the server refuses to publish without a written note. They are all 12 week leaves, so a loss that hits only longer leaves is not caught.

![A draft change that gives three sample cases less, refused without a sign-off note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leave-pay-plan/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|answers| S[Node HTTP server]
  S --> P[Plan function] -->|weeks, pay, tasks| B
  R[(Rules in memory)] --> P
  B -->|draft change| C[Old and new rules on 27 sample cases]
  C -->|no case gets less| R
  C -->|a case gets less| N{Sign-off note?}
  N -->|yes| R
  N -->|no| B
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, using only the built-in HTTP server |
| Page | React 18, built with Vite |
| Rules | TypeScript functions, with no framework and no database |
| Tests | Vitest |

## Run it

Needs Node 22. Run from this folder.

```bash
npm ci
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Rules:** federal thresholds are a simplified reading of family and medical leave law (29 U.S.C. 2611 and 2612). Bereavement follows company policy only.
- **Privacy:** answers are sent to the server to work out the plan and are not kept. Published rules and sign-off notes are kept in memory and seen by every visitor.
- **Limits:** a leave can be 1 to 26 weeks. The sample cases do not include bereavement. The last 20 published versions are listed. A restart returns to version 1.
- **Input:** the server checks every field and answers with an error when one is out of range. The error uses the field's name in the code, such as `hoursLastYear`.
- **Tests:** state pay with the company top-up, the unpaid waiting week, eligibility, near-limit hours, notice dates, bad input, and the sign-off rule.
- **Not included:** sign-in, filing claims, leave taken in separate blocks, holidays, and tax.
