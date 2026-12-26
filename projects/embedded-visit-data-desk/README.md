# Embedded visit data desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://embedded-visit-data-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

For engineers who embed doctor visits in other companies' health apps. The client asks for the visit
data back. This desk checks each wish against what the patient signed, does the job with less
health data (PHI), and gets data back out when a patient withdraws.

**Live demo: [embedded-visit-data-desk-demo.tanglement.dev](https://embedded-visit-data-desk-demo.tanglement.dev)**

All clients, patients and visits are invented.

![The client's wishes against eight patients, with the verdict on top](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/embedded-visit-data-desk/docs/screenshot.png)

## Try it

1. The page opens on **Sleep app** and says not to switch it on: 33 of 52 values must not go out. Press **Use the safe plan**. Diagnosis and medication move into the care card on the phone.
2. In the panel for Ana, press **Send the update**. The request hangs, and the desk says it may still have arrived.
3. Press **Patient withdraws permission**. The desk names what the client may hold and asks for a correction. The banner turns red until that is done.
4. Press **Send the correction**. The client confirms that it dropped everything.
5. Press **Let the late request arrive**. The client's server refuses it as older. To see it fail, press **Reset sample data**, choose `only skips repeats` and repeat: the withdrawn data comes back.

## What it does

| Part | What it does |
|---|---|
| The client's request | Turns a pasted message into wishes, each with a field and a purpose |
| The wishes and how each one travels | Judges each wish for each patient, with the reason; you can change field, purpose and road |
| What Ana allows | Edits a permission, withdraws it or signs a new one |
| Send the update | Sends a signed message to a stand-in client server, and shows what that server holds |
| Check what the client holds | Asks the client's server and compares the answer with the permission |
| Your answer to the client | Writes the reply from the plan, with what their server must do |

## Why it is built this way

- **The purpose decides the road.** To show a diagnosis, the care side draws it in a card and the client's server gets no copy. To pause a program, the server gets `program.action`, not the medication. The client could guess the medication from it, so the permission must cover both. The limit: a visit has one instruction, the fields, purposes and rules are fixed in `lib/rules.ts`, and they are not legal advice.
- **A timeout counts as delivered until proven otherwise.** The attempt is saved under a lock on the patient before the request leaves, so a withdrawal in the same moment still finds it. The limit: the desk cannot tell what the client did with it.
- **Each message replaces the one before.** It carries the full state and a rising number, and the client keeps the highest. The limit: this needs the client's help. With a server that only skips repeats, the banner stays red.
- **A model reads the request, and code checks it.** With `LLM_GATEWAY_URL` set, a wish is kept only if its field and purpose are known and its quote stands in the text. Otherwise word rules read it, and the screen says so. The limit: a real quote can still get the wrong purpose, so the wishes stay editable.

![After the withdrawal: the late request is refused and the client holds nothing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/embedded-visit-data-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[Next.js route: api/desk]
  A --> R[rules.ts: who may get what]
  A --> D[delivery.ts: what may be out]
  A --> P[(PostgreSQL)]
  A -->|signed message| C[Stand-in client server]
  C --> P
  A -. request text only .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 16, React 19 |
| Data | PostgreSQL through `pg`, with parameterised SQL |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | Vitest, with the delivery tests against a real PostgreSQL |
| Container | Docker, with the database inside |

## Run it

Needs Node 22 and an empty PostgreSQL database.

```bash
cd projects/embedded-visit-data-desk
export DATABASE_URL=postgresql://user:password@localhost:5432/visitdesk
npm ci
npm test
PORT=3000 npm run dev
```

Then open http://localhost:3000.

## Technical details

- **Privacy:** the model gets the text of the request and the field list, and no patient record. It also gets a hash of the visitor id. Email addresses, dates and long numbers in the text are masked first. Names are not.
- **Logs:** a send writes a random message id, a number, a count, the outcome and the time taken. A test checks that no patient, field or value is in that line.
- **Visitors:** each browser gets its own desk through a random cookie. The server keeps about 200 desks, and deletes one that was idle for 6 hours when the next new visitor comes.
- **Restart:** the sample data is fresh. The browser offers **Put my request back**. Permissions and sent messages are lost.
- **Signature:** messages carry an HMAC with a time, and the client's server refuses one older than 5 minutes.
- **Limits:** a request holds up to 4000 characters and 12 wishes. Corrections are sent by hand here.
- **Not included:** sign-in, a real mobile SDK, real client addresses, video visits and state law.
