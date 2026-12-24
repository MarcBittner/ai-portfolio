# Owner and Signer Change Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://owner-signer-change-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![Koa](https://img.shields.io/badge/Koa-33333D?logo=koa&logoColor=white)](https://koajs.com/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)

For the account team of a partner that offers investment accounts to businesses. Everyone is checked and has
signed, and then an owner, a signer or an address changes. This app works out who must now be identified and
which checks and signatures the change really reopens. The rest stays valid.

**Live demo: [owner-signer-change-desk-demo.tanglement.dev](https://owner-signer-change-desk-demo.tanglement.dev)**

All businesses, partners and people are invented.

![An application with two steps left and six still good](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/owner-signer-change-desk/docs/screenshot.png)

## Try it

1. Read **Who must be identified**. A holding company bought 30%. Tomas Reyd holds 24% directly, but 27% in fact, so he is now an owner who must be checked. **Left to do** is 2, **Still good** is 6.
2. Press **Run check**. The identity provider answers too late. Press **Try again**: the same check is picked up and passes.
3. On **Beneficial owner certificate**, press **Review and sign**, then **Sign as** Ines Falk.
4. Press **Submit application**. The account opens. Now press **Dele Marsh**, change the **Title** and press **Save change**: only the authorized signer list reopens.
5. For the hard case, press **Reset sample data**, then **Review and sign**, then **let a colleague edit** Tomas Reyd now, then **Sign as** Ines Falk. The signature is refused, and the page shows what changed. Press **Show the new version** and sign that.

## What it does

| Part | What it does |
|---|---|
| Last change | What was edited, and what it reopened |
| Who must be identified | Each person's real share, with the sum behind it. **Add person** adds a signer or a control person |
| Ownership table | **Edit owners**, or **Paste a cap table** |
| Left to do | Checks to run, documents to sign, and anything that blocks submitting |
| If you save this | Inside every edit form: what the edit reopens, and whether it blocks submitting, before it is saved |
| Signing link | The document on its own page, for another device |
| Partner build | One codebase, two partners: other colors, agreement and ownership threshold (25% or 10%). Each keeps its own copy of the sample |

An open account keeps its submitted details until **Submit change**. **Discard change** goes back to them.

## Why it is built this way

- **A proof remembers what it was given over.** Each check and signature stores the exact facts it covered, and holds while those facts are the same. A new email reopens nothing. Limit: proofs do not expire here.
- **Undo costs nobody anything.** If a value goes back, the earlier check and signature match again. Limit: the last six versions of each step are kept.
- **Shares are exact.** Shares are multiplied in whole numbers. Someone at 24.99% is not treated as 25%. Limit: shares are entered with at most two decimals.
- **Nobody signs an old version.** The request carries the facts on the signer's screen. If they are out of date, the server refuses and lists the differences. Limit: nothing proves who pressed the button.
- **No silent overwrite.** Two people can edit different fields at once. If both change the same field in a form, the second sees both values and chooses. Limit: an ownership table counts as one field.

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

## Stack

| Layer | Choice |
|---|---|
| Interface | TypeScript, React 19, Tailwind CSS, Radix UI dialog |
| Forms and data | React Hook Form with Zod, SWR |
| Server | Node 22, Koa |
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

- **Privacy:** no sign-in. Each browser gets its own random session. A signing link contains it, so whoever has the link can change that sample.
- **Restart:** the server holds up to 300 applications in memory. The browser sends its copy back when the server has lost it. A signing link on another device works again only after that. It does not replace a newer version. A real service would use a database.
- **Identity checks:** the provider is a test double inside the app. A tax ID ending in 9001 answers late, 9002 does not match, any other passes. A late check is answered with status 424.
- **Own input:** a pasted cap table takes commas or tabs, one line per holding. Tables over 100%, ownership loops and tables over 120 lines are refused.
- **Tests:** ownership sums and what each change reopens were worked out by hand. Server tests cover the late check, the refused signature, two editors and a restart.
- **Limits:** the rules are simplified and are not compliance advice. Two people with the same name must be told apart in the name.
- **Not included:** document uploads, real identity or e-signature providers, and a script that embeds the module in a partner's page.
