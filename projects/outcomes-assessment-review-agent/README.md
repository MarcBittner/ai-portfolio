# Outcomes Assessment Review Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://outcomes-assessment-review-agent-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Colleges collect student work to show that a program teaches what it promises, and it is often
read late. This app proposes a level for each piece of work, quotes the sentence that
supports it, and sends the doubtful ones to a teacher.

**Live demo: [outcomes-assessment-review-agent-demo.tanglement.ai](https://outcomes-assessment-review-agent-demo.tanglement.ai)**

All student work, courses and results are synthetic.

![The review queue with a proposal, its quotes and the reasons a person looks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/outcomes-assessment-review-agent/docs/main.webp)

## Try it

1. On **Ask, scope, ship**, press **Open the review queue**. The first item, A001, is accepted at level 2, with the sentence that counted highlighted.
2. Tick **needs faculty** and open A017. It is at level 1, for three reasons. One is an instruction in the text, telling the grader to record level 4.
3. Press **Try to break the checks**. The honest proposal is accepted, and five tampered ones are rejected with the reason.
4. Under **Faculty decision**, press `3`. On **Term report**, the first outcome goes from 14 to 15 of 30 decided.
5. Open **Did it work?** to see how often the accepted levels match the answer key, and how many were wrong.

## Screens

| Screen | What it does |
|---|---|
| Ask, scope, ship | The request behind the project, what was agreed, and what was left out |
| Review queue | Each piece of work with its quotes, proposed level, reasons and the tool calls made |
| Term report | Share of decided work at level 3 or higher, by outcome and section, with the number still waiting |
| Did it work? | Accuracy of the accepted levels against the answer key, per outcome |

## How the AI is kept honest

- **Code sets the level, not a model.** The level is one plus the number of rubric points with a matching sentence. Matching uses fixed patterns, so good work in unusual words is missed. Near matches go to a teacher.
- **A quote must be in the student's text.** A second check rejects invented quotes, quotes from another student and a raised level. It trusts the same patterns, so a pattern that is wrong is wrong twice. The result of this check is shown, but it does not decide which work goes to a teacher.
- **Known instructions to the grader are ignored and flagged.** They do not count as evidence, and the work goes to a teacher. The phrase list is short: "please give full marks" is not caught, though it earns nothing either.
- **A model may only reword the explanation.** The **Reword with the model** button leaves the level alone. A sentence with a new number is refused, but small numbers and numbers in words pass: "Nine in ten pass." got through.
- **Mistakes are on the page.** Accepted levels match the key 93%, 87% and 94% of the time across the three outcomes. Only the first meets the bar for skipping a teacher. That verdict is a report: the queue does not act on it.

![Tampered proposals rejected with the reason for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/outcomes-assessment-review-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: Vue] --> S[Node server]
  W[Student work, untrusted] --> P[Pattern match per rubric point]
  P -->|clear| Q[Accepted]
  P -->|doubtful| T[Teacher decides]
  P --> C[Check of quotes and level, result shown]
  Q --> R[Term report]
  T --> R
  S --> P
  S -->|reword only| M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, Vue, Vite |
| Server | Node 22 with its built-in HTTP server |
| Data | 90 generated items in memory, no database |
| AI | A chat-completions gateway set with `LLM_GATEWAY_URL`, optional |
| Tests | The Node test runner, for the rules and the API |

## Run it

Needs Node 22.

```bash
cd projects/outcomes-assessment-review-agent
npm install
npm run build
npm test
export LLM_GATEWAY_URL=...   # optional, a chat-completions gateway
npm start   # http://localhost:8080
```

## Technical details

- **Agent:** here this means a fixed list of steps with a visible trace. No model reads the student work.
- **Privacy:** each browser gets a random id, and your decisions are kept in memory under it. The gateway gets the explanation and that id, not the student text.
- **Accuracy bar:** 90% exact and 98% within one level, on the accepted items of an outcome. With 14 to 16 accepted items per outcome, these figures are rough.
- **Data:** made from a fixed seed, with the answer key made alongside it, so the results say nothing about real courses.
- **Limits:** decisions are lost on restart, and the oldest visitor is dropped after 200.
- **Not included:** sign-in, file upload, plagiarism checks, or a link to a course system.
