# Storage Command Tracker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://storage-command-tracker-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)

Batteries and flywheels at a customer's site cut what the building draws from the grid at
peak times. The order to discharge travels over a network that can lose it, delay it, or
lose the reply. This console shows what was asked, what the unit confirmed, and where the
two disagree.

**Live demo: [storage-command-tracker-demo.tanglement.dev](https://storage-command-tracker-demo.tanglement.dev)**

All sites, units and numbers are invented.

![One unit has not answered, and the cloud and the meter disagree](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storage-command-tracker/docs/main.webp)

## Try it

1. Press **Reset**. Grid draw is 1,340 kW, which is 340 kW over the site's 1,000 kW limit.
2. Click **BAT-1**, leave **Mode** on Discharge and **Power (kW)** on 200, press **Send command**, then **Advance 10 s**. The command reads "Applied", and grid draw falls to 1,140 kW.
3. Click **FW-1**, set its **Link** to **Replies lost** and **Power (kW)** to 150, and press **Send command**. Press **Advance 10 s** five times. The command reads "No answer" after 3 attempts. The meter shows 990 kW, but the units have confirmed only 200 kW.
4. Press **Send same request again**: nothing is sent twice. Press **Check unit state**: the unit was running the order all along, and the command turns to "Applied".
5. Click **BAT-2**, set **Power (kW)** to 100, press **Send command**, then **Advance 10 s**. The unit refuses, because its 8% charge is below the 10% reserve. **Write site note with AI** puts that into words and says what was checked.

## What it does

| Part | What it does |
|---|---|
| Site tiles | Grid draw at the meter, output the units have confirmed, and building load, for each of two sites |
| Unit table | What the cloud wants next to what the unit last reported, with a switch to break its link |
| Command form | Discharge, charge or standby, with the power in kW |
| Commands | Every order with its attempts, status and reason |
| History | Each message in order, a check of the unit's real state, and a note for the site manager |

## How the AI is kept honest

- **The model only words the note.** Statuses, retries and refusals are plain functions in `src/lib/fleet.ts`. No model output changes a command.
- **A note about an unconfirmed command may use only set sentences.** They say what was asked, and that the unit has not replied, refused it, did not confirm in time or got a newer order. Any other note is thrown away. For a confirmed command only the unit, the numbers, the length and the layout are checked, so a false remark can get through.
- **Names and numbers must match the log.** A note that leaves out the unit, or uses a number that is not in the command's log, is thrown away too.
- **The page says what happened.** If the note fails a check, or no model answers, a fixed sentence is shown with the reason.

![A refused command, with a fixed note shown because the model's draft failed a check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storage-command-tracker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Console page] --> R[Next.js route handlers]
  R --> F[Command rules and state in memory]
  F -->|order, up to 3 attempts| U[Simulated units]
  U -->|reply, may be lost| F
  R -->|one command's log| M[Language model]
  M --> C{Note checks} --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15 with route handlers as the API, React 19, Tailwind CSS |
| State | One object in memory; no database |
| AI | A model behind a chat completions endpoint, set with `LLM_GATEWAY_URL` |
| Tests | Vitest |

## Run it

Needs Node 22. Run from this folder. Without `LLM_GATEWAY_URL` the note is always the fixed sentence.

```bash
npm ci
npm test
npm run dev   # http://localhost:3000
```

## Technical details

- **Retries are safe:** every command has a version. A unit ignores an older version that arrives late, and does not run a repeat twice.
- **Repeats and stale screens:** a request carries a key and the version the operator was looking at. The same key returns the first command. A command from an old screen is refused.
- **Expiry:** an order is sent again after 15 seconds without a reply, up to 3 attempts, and expires after 60 seconds. A unit that comes back online gets only the latest order, and never one that has expired.
- **Time:** the clock moves only when you press **Advance 10 s**, so each failure can be repeated.
- **Privacy:** no personal data is asked for. The note request sends the model one command's log.
- **Data:** two sites and five units, shared by all visitors. **Reset** or a restart clears it. The log holds 200 commands.
- **Tests:** the command life cycle under lost, late and offline links, the request rules, and the note checks.
- **Not included:** sign-in, storage, real devices or messaging, and scheduling by tariff.
