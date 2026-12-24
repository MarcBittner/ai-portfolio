# Agent team spec gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-team-spec-gate-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A coding agent given a vague ticket will guess, and may report success on work that does
not do what was asked. This app checks that a ticket is precise, then tests what the agents
hand back against it.

**Live demo: [agent-team-spec-gate-demo.tanglement.ai](https://agent-team-spec-gate-demo.tanglement.ai)**

The storefront, tickets and agents are invented. The agents are scripted, with planted faults.

![An agent's claims checked against the ticket, with failures](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-team-spec-gate/docs/main.webp)

## Try it

1. Choose "Subscription checkout endpoint" and press **Send it to the agent team**. In round 1 some claims turn out false. In round 2 they hold, and the run reports the work as merged.
2. Choose "Experiment assignment endpoint" and send it. One agent still fails after round 2, so its work is held back.
3. Choose "Make checkout fast and user-friendly" and press **Check the ticket**. It is not executable, and the failed rules are listed.
4. Press **Run the experiment** to see the two arms, the split check and a verdict.
5. Press **Assign this user** twice. The same variant comes back.

## What it does

| Part | What it does |
|---|---|
| Ticket check | Looks for a typed contract and criteria a machine can test |
| Agent team | Scripted workers that each claim their criteria pass |
| Verifier | Calls what each worker built and compares the replies with the ticket |
| Experiment assignment | Puts a user in a variant by hashing the experiment and user |
| Experiment read-out | Checks the traffic split, then the difference in conversion |

## Why it is built this way

- **A vague ticket stops before any agent.** A ticket with an error finding is refused. Limit: the vague-word test is a short fixed list, so other loose wording passes.
- **A claim is not taken as proof.** The verifier runs each claimed criterion and checks field names and types in a successful reply it judges. Limit: it tests only what the criteria and contract say.
- **Retries are bounded.** A worker gets 2 rounds. After that the run says a person should review. Limit: no review step is built.
- **Assignment does not use chance.** A SHA-256 bucket of experiment and user picks the variant. Limit: changing the weights can move users.
- **The split is checked before the verdict.** A badly uneven split gets a verdict telling you not to read the result. Limit: the figures are still shown, and the visitors are simulated.

![A vague ticket refused with its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-team-spec-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> L[Ticket check]
  L --> W[Scripted workers]
  W --> V[Verifier]
  V -->|failures| W
  V --> R[Merged or held]
  S --> E[Assignment and read-out]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, the built-in HTTP module |
| Page | One HTML file with its own script |
| Agents | Scripted, no model |
| Storage | None |
| Tests | Node's built-in test runner |

## Run it

Needs Node 22.

```bash
npm install
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Ticket rules:** criteria need the words "when" and "then", each needs a machine check, and each declared error status needs a criterion. A required response field with no check is only a warning.
- **Statistics:** a chi-square test on the split, a two-proportion z-test on conversion, and an estimate of visitors needed for each arm.
- **Privacy:** there is no sign-in. The sample checkout endpoint remembers user ids until restart.
- **Tests:** they cover the ticket check, the pipeline, assignment and the read-out.
- **Not included:** no real code generation, no repository, no merge and no real traffic.
