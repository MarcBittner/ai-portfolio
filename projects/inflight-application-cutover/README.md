# Inflight Application Cutover

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://inflight-application-cutover-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![Koa](https://img.shields.io/badge/Koa-33333D?logo=koa&logoColor=white)](https://koajs.com/)
[![gRPC](https://img.shields.io/badge/gRPC-244C5A)](https://grpc.io/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)

A company that opens business accounts moves to a new version of its account API. Some customers are
halfway through the old form. This app decides who moves now, who finishes first and who must wait. It
carries their answers over and asks only for what the old form never knew.

**Live demo: [inflight-application-cutover-demo.tanglement.dev](https://inflight-application-cutover-demo.tanglement.dev)**

All partners, businesses and people are invented.

![Eight half-finished applications with advice, and the customer's new form beside them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inflight-application-cutover/docs/screenshot.png)

## Try it

1. Under **What goes wrong during the move**, choose **The first customer saves on the old form** and press **Move 4 applications**. Three move. Tidewater Roofing Inc does not, and the page shows what its customer changed: Lena Abara's share, from not given to 20%.
2. Choose **The new API's first answer is lost** and press **Move 1 application**. The move is interrupted, and the customer's form says the answers are safe.
3. Press **Finish the move**. The new API had already made the application, so it is taken up and not made twice.
4. Under **What the customer sees**, fill in the form: the kind of corporation, who runs the business, two signatures. Press **Submit application**.
5. Press **Reset sample data**, then set **Old form closes on** to January 14, 2027. The advice for Marlow and Finch Dental LLC changes from **Let it finish** to **Move**, with the reason.

## What it does

| Part | What it does |
|---|---|
| Application list | **Move**, **Let it finish** or **Hold** for each customer, with the reason and the work left on both forms |
| What happens to the answers | Every old field, where it goes, and whether it is carried, worked out or asked |
| What the customer sees | The embedded form in the partner's colors, as a working preview or for real |
| Paste an application | Your own JSON in the old API's shape, with errors by field |
| Move back to the old form | Undoes a move until something was added on the new side |
| Deliver the provider's late answer | An identity check started before the move, answered after it |

## Why it is built this way

- **A gap is never filled with a guess.** The old API sends 0 for "no answer" and for "0%", so a share of 0 is asked again. A job title never makes someone the person who runs the business.
- **An approval counts only for the facts it was given on.** The old form accepts a check by its status. Here each check carries the name, birth date and address it was run on. If one of them changed, or the check is too old for the partner, it is run again.
- **Fewer questions win, if there is time.** The advice compares the work left on both forms, and the customer's own pace with the closing date.
- **A move can stop anywhere.** The old application is locked at the revision that was reviewed. The new one is made under a key of id and revision. Running the move again finishes it without a double.
- **One set of rules.** The preview uses the same functions as the server.

![A move that stopped halfway, and the paused form the customer sees](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inflight-application-cutover/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  D[Desk page] -->|plan, move, move back| K[Koa server]
  E[Embedded form in an iframe] -->|answers, signatures| K
  E -->|height, saved| D
  R[Shared rules] --> K
  R --> E
  K -->|gRPC| O[Old account API]
  K -->|gRPC| N[New account API]
  O --> M[(Memory)]
  N --> M
```

## Stack

| Layer | Choice |
|---|---|
| Interface | TypeScript, React 19, Tailwind CSS, React Aria Components, Radix UI dialog |
| Forms and data | React Hook Form with Zod, SWR |
| Server | Node.js 22, Koa, gRPC with two proto contracts |
| Build and tests | Vite with two pages from one codebase, Vitest |

## Run it

Needs Node 22.

```bash
npm ci
npm run build
npm start        # http://localhost:8080
npm test
```

## Technical details

- **Contracts:** `proto/accounts_v1.proto` and `proto/accounts_v2.proto`. Both account services run inside the same process here. The Koa server reaches them only through gRPC, with a deadline on every call.
- **Partner builds:** two partners differ in colors, corners, product name, agreement version, ownership threshold and how long a check stays valid.
- **Privacy:** there is no sign-in. Each browser gets a random workspace, so visitors do not see each other's data. Whoever has a customer's link can change that sample.
- **Restart:** records are held in memory, for up to 300 workspaces. After a restart the sample data is back, and an open page says so.
- **Test doubles:** the identity provider is simulated, and every new check passes. Typing a name stands in for an e-signature.
- **Dates:** the sample has its own fixed today, January 12, 2027.
- **Tests:** the advice, the questions left and the 90-day limit were worked out by hand first. Server tests run over real gRPC and cover the late save, the lost answer, two moves at once, the late check and two visitors.
- **Limits:** the pace is a simple average, and the ownership rules are simplified. This is not compliance advice.
- **Not included:** document uploads, real identity or signature providers, and embedding on another site's domain.
