# Coach memory miss desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coach-memory-miss-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

An AI coach sends a member to a business partner who left months ago. The engineer who owns it must find
out why, and a quick fix often makes the coach forget something else. This desk names the memory step that
failed, tries a fix, and replays it on past messages of other members before it goes live.

**Live demo: [coach-memory-miss-desk-demo.tanglement.dev](https://coach-memory-miss-desk-demo.tanglement.dev)**

All members, conversations and messages are invented.

![One complaint, the four memory steps, and the step that broke](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coach-memory-miss-desk/docs/screenshot.png)

## Try it

1. Open the page. The coach told Nadia about a partner who had left. **Update** is marked **Broke here**: the old note was left open.
2. Press **Quick fix: fade old notes**, then the button that starts with **Replay on all**. Nadia comes right, but the answer is **Hold: do not release**. The coach would forget that Marcus is sober.
3. Press **Mend this miss**. It changes one setting, to **Close on a stated change**. Replay again: **Ready to release**. 8 members gain, and Milo loses.
4. Press **Make it live**. Nadia's reply no longer names the partner. Under **Versions**, press **Roll back** to undo it.
5. Open **Add a miss**, press **Fill in an example**, then **Read the conversation**. Mark a line and press **Add it and find the fault**.

## Screens

| Screen | What it does |
|---|---|
| Find and fix | One complaint, the four steps with their settings, the replay, the release and the way back |
| Test set | The messages with known answers, and how many fail at each step |
| Add a miss | Takes your own conversation and marks, and adds the case to your test set |

## How the AI is kept honest

- **The fault is found by running it again.** When a step loses a note, that step is repaired by hand and the case runs once more, so a second fault behind the first one shows too. The limit: someone has to mark which past lines matter.
- **One serious case holds a release.** So does a group of members that loses more than it gains, or a prompt that grows past your limit. The server replays again before it releases. The limit: a serious case that is wrong already does not hold.
- **Members are counted, not messages.** A sign test asks how often coin tosses would do as well. Above 5% the answer is "Too little evidence". The limit: the sample is small and picked by hand.
- **A model reply is checked against its notes.** If it ignores a note it was given, or brings up one it was not given, it is thrown away and the rule-based coach answers. The screen says who wrote the reply. The limit: these are word checks. They do not read meaning.

![A quick fix held, with the members it would hurt](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coach-memory-miss-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Vue page] --> S[Node server]
  S --> E[extract.ts: line to note]
  E --> D[(PostgreSQL)]
  S --> Q[recall.sql: update, limits, score] --> D
  Q --> P[diagnose.ts: pick, fit, find the fault]
  P --> G[gate.ts: release rule]
  P --> C[coach.ts: reply and check]
  C -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Vue, TypeScript, Vite |
| Server | Node 22 with its own HTTP module, TypeScript run without a build |
| Data | PostgreSQL 15 in the container, full-text search, one recall query for the whole test set |
| AI | A model gateway if `LLM_GATEWAY_URL` is set, else rules |
| Tests | Vitest, with the recall query run in a real PostgreSQL |
| Container | Docker |

## Run it

Needs Node 22.18 or newer and an empty PostgreSQL database. The app and its tests drop and recreate their four tables there.

```bash
cd projects/coach-memory-miss-desk
npm ci
npm run build
export DATABASE_URL=postgres://user:password@localhost:5432/missdesk
npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** each visitor has a separate workspace under a random key, with no sign-in. Your own cases stay in the browser and in the demo's database until a reset, a restart or 300 newer workspaces.
- **Model:** with a gateway set, it receives the notes, the message and the workspace key, and only when you press **Ask the coach again**. The replay judges which notes reach the coach, not the wording.
- **After a sleep:** the database starts empty. The page hands back your versions and cases, and the server checks them again.
- **Two releases at once:** a release decided on an older version or test set is refused.
- **Assumptions:** four characters count as one token.
- **Main choice:** notes are found by words and subjects, so a score can be worked out by hand. Embeddings were not taken; they would replace the score in `src/recall.sql`.
- **Limits:** notes are written by English word rules with 19 subjects. A change told in other words is missed, as the Jonas case shows.
- **Not included:** accounts, alerts and a live experiment. The page only works out its size.
- **At ten times the size:** run the replay as a background job.
- **Real member data:** coaching talks hold health facts. They need consent, a contract with the model provider, and deletion that reaches the test set.
