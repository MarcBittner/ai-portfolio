# Database Cell Change Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cell-provisioning-planner-ts.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Groups of customers share a database cluster, and each group is called a cell. Before a
change goes to many cells, this planner shows new settings, who the change would reach and
what could go wrong. It proposes fixes and checks the result again.
Then it waits for a named approver.

**Live demo: [cell-provisioning-planner-ts.demo.tanglement.ai](https://cell-provisioning-planner-ts.demo.tanglement.ai)**

The fleet and its customers are invented, and applying a change is simulated.

![Change preview with each cell's changes and the share of traffic per wave](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cell-provisioning-planner-ts/docs/main.webp)

## Try it

1. The page loads the December release. Press **Analyze** to see changes per cell, database processors against each cell's limit, and the traffic and customers in each rollout wave.
2. Open **2. Findings**. Five problems are listed, such as 104 processors requested against a limit of 96. Each has the computed evidence, a suggested fix and a button, **Explain with model**.
3. Open **3. Approve and apply**. **Apply as requested** is blocked. Type an approver name, tick the box, then press **Approve and apply proposed plan** to see the simulated waves and an audit list.
4. Press the button "2. Router bump, every cell at once", then **Analyze**, then open **2. Findings**. The wave with all the traffic is flagged.
5. Press the button "3. Small capacity nudge (control)", then **Analyze**, then **2. Findings**. It says "No action: no safety finding."

## Screens

| Screen | What it does |
|---|---|
| 1. Change preview | Live and new values per cell, processor use and traffic per wave |
| 2. Findings | Problems with evidence, fix and difference |
| 3. Approve and apply | An attempt to apply the request as it is, the proposed rollout and the approval form |
| Tenant routing | Each customer's home cell, failover and wave |
| Bring your change | Review your own YAML document |
| Eval | Scores the checks against stored answer keys for three scenarios |

## How the AI is kept honest

- **Code decides and the model only writes notes.** Differences, processor sums, checks, fixes and wave order are plain functions. Limit: they know only the rules written into them.
- **A model note is checked for numbers.** Each run of the digits 0 to 9 in the reply must also appear in the facts sent, or a template is shown. Limit: the check is about numbers and length, so a number written as a word can pass, and so can a wrong sentence.
- **A fix is labelled verified or not.** The planner applies it to a copy and checks again. Limit: the proposed plan is blocked while findings remain, and an odd input can make a fix fail and refuse the whole review.
- **Approval carries a plan hash.** Apply asks for an approver name and the short hash of the proposed changes and waves. Limit: the hash leaves out other parts of the file, such as cell limits and routing, and the name is not checked against any sign-in.

![Proposed rollout in waves beside the approval form](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cell-provisioning-planner-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> S[Node HTTP server]
  S --> E[Diff, checks, fixes, waves]
  E --> D[(Invented fleet in YAML)]
  S -. notes, optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript |
| Server | Node `http`, no framework |
| Documents | YAML, read with `yaml` |
| Page | One HTML file with its own script |
| Tests | Node test runner |

## Run it

Needs Node. The commands below were run on Node 22. Then open port 8080.

```bash
npm ci
npm test
npm run eval
npm start
```

## Technical details

- **Input:** one YAML file with a policy, cells, a customer routing table, changes and a rollout. Among other things, a cell has a region, a traffic share, a processor limit, hand edits to keep and its live state.
- **Checks:** processor quota, settings not offered in a region group, engine version jumps beyond the policy's step or downgrades, a new value for a setting listed as a hand edit, both halves of a failover pair in one wave, and too much traffic in one wave. The traffic cap is 30 percent by default; equal to the cap passes.
- **Waves:** when a wave check fails, staging cells go first, then production cells are placed into waves without failover partners together. A cell over the cap on its own stays over it.
- **Model:** set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway for model-written notes. Without it, or on an error, a template is shown and labelled.
- **Eval:** `npm run eval` writes `eval-report.md`.
- **Data:** the built-in fleet and scenarios are in `scenarios/`.
- **Limits:** the region and processor tables are short stand-ins. Reviews are not saved to a database, and no real database is touched.
- **Not included:** sign-in, a connection to a cloud account and persistence.
