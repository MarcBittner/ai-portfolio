# Terraform gate for a patient database

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://phi-database-terraform-gate-ts.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

One line in a setup file can put a patient database on the open internet, or delete it. This gate
reads each planned change before it is applied, stops the ones that break its rules, offers a fix
where there is a safe one, and checks that fix before the change may go in.

**Live demo: [phi-database-terraform-gate-ts.demo.tanglement.ai](https://phi-database-terraform-gate-ts.demo.tanglement.ai)**

The changes, databases and names are invented, and no real cloud is touched.

![The merge queue after a run, with ejected changes and the rules that fired](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phi-database-terraform-gate-ts/docs/main.webp)

## Try it

1. Press **Reset the queue**, then **Run the gate on the queue**. One change is ready and four are ejected, each with the rules that fired.
2. On the first ejected change press **Amend from drafted fix**, then **Run the gate on the queue** again. It is now ready. Press **Approve and merge**.
3. Press **Amend from drafted fix** on the change that renames the payments database. It refuses: the plan would delete the database, and that needs a person.
4. Under **Or inspect one change**, press **Draft the fix** and read the difference. Then press **Try a bad fix**: it is rejected, because it switches off deletion protection.
5. Press **Run the labelled cases**. The gate gets 13 of 13 right, and the shortcut "block any delete" gets 6.

## What it does

| Part | What it does |
|---|---|
| Merge queue | Five waiting changes, checked in order, with the ones that fail taken out |
| Or inspect one change | One plan as text, open to editing, with the problems found in it |
| Fix it | A drafted fix, a fix proposed by a model, a deliberately bad fix, and a note for the pull request |
| Approve | Asks for a name, and refuses while a problem is open |
| Does the gate get it right? | The rules scored on labelled cases, next to a simpler rule |

## How the AI is kept honest

- **Fixed rules decide what is blocked.** Seven rules look for public access, an open port, missing encryption, short backups, missing delete protection, unencrypted connections and deletion. They know a short list of resource types: a deleted database cluster passed, and so did an open network written as two halves.
- **A model's fix gets the same check as the drafted one.** It may set only listed settings to safe values, and the rules run again on the result. The gate can still accept a fix that is too strict: one that removed the whole list of inbound rules passed.
- **Some changes get no automatic fix.** Deleting a database, or encrypting one that is already running, is left to a person. The gate sees only the plan, so it does not know if a backup exists.
- **A model's note is checked before it is shown.** A note that names an unknown resource, or calls a blocked change safe, is replaced with one written by code. The second test is a list of phrases, and "poses little danger" got through.
- **A merge needs a passed check and a name.** The rules run once more at the moment of merging. The name is typed, not verified, and the page fills in "release owner" when it is left empty.

![A drafted fix and its difference, accepted by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phi-database-terraform-gate-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Planned change as JSON] --> R[Rules]
  R -->|clean| Q[Ready to merge]
  R -->|problem| X[Ejected]
  X --> F[Fix drafted by code]
  X --> M[Fix proposed by a model]
  F --> V[Allowed settings, then rules again]
  M --> V
  V -->|accepted| R
  Q -->|name and last check| G[Merged]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, NestJS, Node 22 |
| Screen | One HTML page, no framework |
| Input | The output of `terraform show -json` |
| AI | A chat-completions gateway, if one is set with `LLM_GATEWAY_URL` |
| Tests | Vitest and Supertest |

## Run it

Needs Node 22. No database, no cloud account and no key. The page opens on port 8080.

```bash
npm install
npm test
npm run eval
npm run build
npm start
```

## Technical details

- **Privacy:** no sign-in, and visitors share one queue. When a gateway is set, the problems found, resource names and the visitor address go to it, not the whole plan.
- **Without a model:** the drafted fix and a note written by code still work, and the page says the model is unavailable.
- **HIPAA references:** each problem points at a related safeguard. This is not proof of compliance.
- **Data:** in memory: up to 20 queue entries and the last 20 approval attempts. A restart clears them.
- **Tests:** 14 tests cover the rules, the fixes, the queue, the notes and the API. The labelled cases score the rules, not a live model.
- **Not included:** a link to a real repository or cloud, and running the change itself.
