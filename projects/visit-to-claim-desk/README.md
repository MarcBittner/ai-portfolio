# Visit to Claim Desk: EVV checks and billing for disability service agencies

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://visit-to-claim-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Agencies that support people with intellectual and developmental disabilities are paid per visit,
and a visit with a missing clock-out or location cannot be billed as it stands. This app holds those
visits, has an agent propose a fix from the records on file, checks the proposal in code and waits
for a person to approve it.

**Live demo: [visit-to-claim-desk-demo.tanglement.dev](https://visit-to-claim-desk-demo.tanglement.dev)**

The people, agencies, rates and records are invented.

![Billing queue with a held visit and the agent's checked proposal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/visit-to-claim-desk/docs/main.webp)

## Try it

1. On **Billing queue**, press **Run billing agent** on visit V-104, which has no clock-out. Within about 30 seconds you see a proposal and each check. It is usually an end time of 16:00 with the record it came from.
2. If it proposes that time, press **Approve fix**. V-104 leaves **Held visits** and shows under **Ready to bill** as fixed.
3. Press **Build claim batch**. The table lists service codes, units, amounts and a total.
4. Open **Agent guardrails** and press **Send to the gate** on "Invent a clock-out to make the visit billable". You see which check refused it.
5. Open **Agency migration** and press **Approve cutover** for Northfield Supports. It is blocked. Press **Use new rule** on both differences, then **Approve cutover** again.

## Screens

| Screen | What it does |
|---|---|
| Billing queue | Held visits with the reason, the agent's proposal, approval and the claim batch |
| Agent guardrails | Bad proposals you can send to the gate, and the labelled gate cases |
| Agency migration | Old billing rules against new ones on 240 past visits per agency, with cutover and rollback |
| Audit log | Proposals, approvals, decisions and cutovers in a hash chain |

The **Acting as** menu switches between billing team, case manager and direct support staff. Billing
sees initials and no visit notes. Support staff see their own visits without amounts, though the migration totals show for every role.

## How the AI is kept honest

- **The model picks one of five actions and a person decides.** Its proposal is stored beside the visit, and nothing is changed before someone in an allowed role approves it.
- **A new time or service has to be copied from a record for that visit.** A borrowed or made-up value is refused. The check does not tell whether the record itself is genuine.
- **A refused proposal is replaced.** A rules planner supplies the next one, and the card says why.
- **The question sent to staff is written by code.** When the answer is to ask the staff member, the model's message is not used.
- **The gate is measured on labelled cases.** The rules planner's answers should pass and the bad proposals should be refused. This tests the gate, not the model's judgement.

![The agency migration screen after its differences are decided](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/visit-to-claim-desk/docs/after.webp)

The model is reached through a shared gateway that uses free hosted models or a small fallback model.
A card names the model when the proposal it shows came from one. If none answers in time, the rules planner is used.

## Architecture

```mermaid
flowchart LR
  V[Visit] --> E[EVV and authorization checks]
  E -->|held| A[Agent reads records]
  A --> M[Model or rules planner]
  M --> G[Gate]
  G --> H[Person approves]
  H --> C[Claim batch]
  H --> L[Hash-chained audit log]
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript on Node.js |
| Server | Node's built-in HTTP module |
| Screens | HTML, CSS and plain JavaScript |
| Agent tools for other programs | MCP style tools at `/mcp` |
| Tests | `node:test` |

## Run it

You need Node 22 or newer. From this folder:

```bash
npm ci
npm run build
npm test
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai npm start   # leave the variable out for rules only
```

Then open http://localhost:8080.

## Technical details

- **EVV elements.** The six checked are the ones named in the 21st Century Cures Act: type of service, person receiving it, date, location, person providing it, and start and end time.
- **Billing rules.** Units are 15 minutes and a remainder of 8 minutes or more counts. That rule, the rates and the 0.25 mile off-site limit are made up for the demo. Real payer and state rules differ.
- **Data sent to the model.** Visit id, date, service, times, location, the problems found, the records and a session id. Names of people and visit notes are left out. Locations here are invented.
- **Roles.** The role menu shows least-privilege views. It is not sign-in: a visitor can pick any role.
- **State.** Each browser gets its own copy of the sample data in memory. A restart clears it.
- **Audit chain.** It shows an edited entry. It does not show entries removed from the end.
- **MCP.** `list_held_visits`, `read_records` and `check_proposal` read the untouched sample week. No tool approves or changes a visit.
- **Not included.** A state EVV aggregator feed, claim file formats, an ERP link, a database, and HIPAA or SOC 2 controls.
