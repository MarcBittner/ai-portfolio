# Permit plan review: check a building plan against written rules

[![Live demo: off](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/permit-plan-review-agents)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Before anyone may build, a reviewer checks setbacks, height, door widths and exits by hand,
and the same mistakes return with each new drawing set. This app runs those checks on a
small plan and points at each problem on the drawing.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/permit-plan-review-agents)**

The building, its measurements and the clause numbers are invented.

![Review findings with a door lit on the floor plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/permit-plan-review-agents/docs/main.webp)

## Try it

Start the app (see Run it), then:

1. Press **Run review** on Rev A. Nine findings appear. Click "Door clear width, D4": the door lights up, with the clause and both numbers.
2. Tick **Agents crash and retry** and press **Run review** again. The timeline shows retries and the findings stay the same.
3. Tick **Egress agent is down** and run. The result says INCOMPLETE and names the agent not reviewed.
4. Untick it and press **Resume or replay**. The egress step runs and the other two come back as cached.
5. Pick Rev B in the list and run it. It shows seven findings fixed, one still open, one new and the ramp now a judgment call.

## What it does

- **Submission:** pick a revision and see its site and floor plan.
- **Review:** the status, a timeline of agent steps and the findings.
- **What changed since Rev A:** fixed, still open, new and changed findings.
- **Evaluation:** offline cases with expected values written by hand.

## How the AI is kept honest

- **Code measures and decides.** Three agents, for zoning, egress and accessibility, are plain functions over the plan. The model never sets a verdict.
- **A model sentence is checked for its digits.** It is rejected if it lacks the measured or required value, or runs over 300 characters. Digits found in neither those values nor the element name also reject it. Meaning and numbers written as words are not checked.
- **A failed agent makes the review incomplete.** An agent gets two retries with growing waits. If it still fails, the status is INCOMPLETE, whatever the other agents found.
- **A near miss goes to a person.** A value that fails its limit by under 2% is a judgment call, not a violation.

![A comparison of the two revisions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/permit-plan-review-agents/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page with SVG plans] --> S[node:http server]
  S --> W[Review workflow]
  W --> Z[Zoning]
  W --> E[Egress]
  W --> A[Accessibility]
  S -->|on request| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Web | Plain JavaScript and SVG |
| Server | TypeScript on Node, `node:http` |
| Data | In memory, per page load |
| Tests | The Node test runner and an offline evaluation |

## Run it

Needs Node 20. On Node 22 the `npm test` script fails as written.

```bash
npm ci
npm test
npm run eval
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Rules:** twelve, in three groups. Walking distance runs from the centre of a room to an exit, through door points, with rooms treated as rectangles.
- **Resume:** finished steps are kept with the page's state and returned as cached. **Run review** starts a fresh run.
- **Findings** have an id made from the rule and the element, so two revisions can be compared.
- **Model wording:** `LLM_GATEWAY_URL` points at a chat completions gateway. Without it, the **Word this with the model** button is not shown and each finding keeps its fixed sentence.
- **Data:** state is kept in memory. It is dropped after 30 minutes without use, or sooner when more than 200 page states are held.
- **Not included:** real drawing files, a real building code, a database and sign-in.
