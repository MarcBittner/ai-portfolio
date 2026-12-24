# Owner and Signer Change Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://owner-signer-change-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![Koa](https://img.shields.io/badge/Koa-33333D?logo=koa&logoColor=white)](https://koajs.com/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)

A business opens an investment account through a partner's app. Everyone is checked and has signed, and then
an owner, a name or an address changes. This app works out who must now be identified and which
checks and signatures the change really reopens. Everything else stays valid.

**Live demo: [owner-signer-change-desk-demo.tanglement.dev](https://owner-signer-change-desk-demo.tanglement.dev)**

All businesses, partners and people are invented.

![An application with two steps left and six still good](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/owner-signer-change-desk/docs/screenshot.png)

## Try it

1. Read **Who must be identified**. A holding company bought 30%. Tomas Reyd holds 24% directly, but 27% in fact, so he is now an owner who must be checked. **Left to do** is 2, **Still good** is 6.
2. Press **Run check**. The identity provider answers too late. Press **Try again**: the same check is picked up and passes.
3. On **Beneficial owner certificate**, press **Review and sign**, then **Sign as Ines Falk**.
4. Press **Submit application**. The account opens.
5. For the hard case, press **Reset sample data**, then **Review and sign**, then **let a colleague edit Tomas Reyd now**, then **Sign as Ines Falk**. The signature is refused, and the page shows what changed. Press **Show the new version** and sign that.

## What it does

| Part | What it does |
|---|---|
| Last change | What was edited, and what it added, reopened or left alone |
| Who must be identified | Each person's real share, with the sum behind it |
| Ownership table | **Edit owners**, or **Paste a cap table** from a spreadsheet |
| Left to do | Checks to run, documents to sign, and anything that blocks submitting |
| If you save this | Inside every edit form: the effect of the edit before it is saved |
| Signing link | The same document on its own page, for a signer on another device |
| Partner build | One codebase, two partners: other colors, agreement and ownership threshold |

After the account is open, any edit starts a change. The account keeps its submitted details until **Submit change**, and **Discard change** goes back to them.

## Why it is built this way

- **A proof remembers what it was given over.** Each check and signature stores the exact facts it covered. It holds while those facts are the same. A new email reopens nothing. A signer's new title reopens only the signer list.
- **Undo costs nobody anything.** If a value goes back, the earlier check and signature match again.
- **Shares are exact.** Ownership is multiplied through every company in whole numbers. Someone at 24.99% is never shown, or treated, as 25%.
- **Nobody signs what they did not read.** The signing request carries the facts on the signer's screen. If they differ from the current ones, the server refuses and lists the differences.
- **No silent overwrite.** Two people can edit different fields at once. If both change the same field, the second sees both values and chooses.

![A signature refused because the document changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/owner-signer-change-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  UI[React forms and signing page] -->|edit, check, sign, submit| K[Koa server]
  R[Shared rules: ownership, plan, edits] --> UI
  R --> K
  K --> M[(Applications in memory)]
  K --> V[Identity provider test double]
  UI --> L[(Copy in browser storage)]
  L -->|put back after a restart| K
```

The browser previews a change with the same rules the server decides by.

## Stack

| Layer | Choice |
|---|---|
| Interface | TypeScript, React 19, Tailwind CSS, Radix UI dialog |
| Forms and data | React Hook Form with Zod, SWR |
| Server | Node.js 22, Koa |
| Build and tests | Vite, Vitest |

## Run it

Needs Node 22.

```bash
npm ci
npm run build
npm start        # http://localhost:8080
npm test
```

## Technical details

- **Privacy:** there is no sign-in. Each browser gets its own random session, so visitors do not see each other's data. A signing link contains that session, so whoever has the link can open and change that sample.
- **Restart:** the server holds up to 300 applications in memory. The browser sends its copy back when the server has lost it. The server checks that the copy is well formed, and never replaces a newer version with an older one. A real service would use a database instead.
- **Identity checks:** the provider is a test double inside the app. A tax ID ending in 9001 answers late, 9002 does not match, any other passes. A late check is answered with status 424. A failed check cannot be repeated until a detail changes.
- **Own input:** a pasted cap table takes commas or tabs, one line per holding, with an optional kind. Tables over 100% and companies that own each other are refused.
- **Tests:** the ownership sums and the list of what each change reopens were worked out by hand first. Server tests cover the late check, the refused signature, two editors and a restart.
- **Limits:** the ownership rules are simplified and are not compliance advice. Two people with the same name must be told apart in the name.
- **Not included:** document uploads, real identity or e-signature providers, and a script that embeds the module in a partner's page.
