# Hair color shade storefront

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hair-color-shade-storefront-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

Buying hair color online goes wrong when the shade is wrong, and some people should not
color at home at all. This store helps a shopper pick a shade and have it delivered on a
schedule, and points risky cases to a salon colorist.

**Live demo: [hair-color-shade-storefront-demo.tanglement.dev](https://hair-color-shade-storefront-demo.tanglement.dev)**

The shades, prices and salons are invented, and no payment is taken.

![Three shade matches with the reason each one fits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hair-color-shade-storefront/docs/main.webp)

## Try it

1. Press **Show my shades**. Three matches appear, starting with Walnut, each with its reason.
2. Press Walnut, then **Add to bag**. Type an email address and press **Place test order**. The order total is $27.20.
3. Press **Manage my subscription**, then **Skip next box**. The shipping date moves six weeks and the change is listed.
4. Press **Find my shade**. In **Your question** type `Box dye gave me a rash last time` and press **Ask**. The guide answers with no shade. Press **Book a colorist**, choose a **Time** and press **Book visit**. The note shows the warning your colorist will see.
5. Press **Site checks**, then **Run guide checks**. It reports 10 of 10 passed.

## Screens

| Screen | What it does |
|---|---|
| Find your hair color shade | A finder with five lists and a reaction checkbox, a box to ask the color guide, and all 15 shades |
| Shade | One shade, with delivery every 4, 6 or 8 weeks, or bought once |
| Checkout | One item and a test order, by email address |
| My subscription | Change shade or timing, skip, pause, resume or cancel |
| Book a salon visit | Book a time at one of two invented salons, with a note |
| Speed and guide checks | Web speed figures from your visit, and the guide checks |

## How the AI is kept honest

- **Rules choose the shades, and a model only words the reply.** The limit: the rules read your question by keywords and can misread it.
- **The reply is checked before it is shown.** A reply that spells out an unsuitable catalogue shade by its exact name, or uses a listed safety phrase as written, gives way to the store's own wording, and the screen says so. The limit: a shade name written with a hyphen, an invented name or "perfectly safe" passes if an allowed shade is named too.
- **Some cases go to a salon without asking a model.** The words "rash", "allergy", "henna" and "bleach" do this, and so does the word "lighter" in a question that also says "box dye". The limit: matching is by keyword, so "lighten" or "I reacted badly to dye" is missed.
- **The shade list arrives as server-rendered pages.** The first page holds its shade cards before any JavaScript runs. The limit: ordering and booking need JavaScript.

![The color guide refusing to offer a shade after a rash](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hair-color-shade-storefront/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Vue pages in the browser] -->|JSON and event stream| S[Express server]
  S --> R[Shade and salon rules]
  R -.->|wording only, optional| M[Language model]
  M -.->|checked reply| R
  S --> D[(Sessions in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Front end | TypeScript, Vue, Vue Router, Pinia, Vite |
| Server | Express, server-side rendering |
| Tests | Vitest, Playwright with axe |

## Run it

Tried with Node 22. The browser tests need a Chromium download.

```bash
cd projects/hair-color-shade-storefront
npm ci
npm run build
npx playwright install chromium
npm test
npm start
```

Then open http://localhost:8080. No model is needed. To use one, set `LLM_GATEWAY_URL` to the base address of a chat completions service that needs no key and no model name.

## Technical details

- **Privacy:** there is no sign-in. A cookie holds a session id. The email address is checked for its shape and not saved. With a model set, a question is sent to it only when the rules have found shades to offer.
- **Limits:** the server keeps 500 sessions in memory, lost on restart.
- **Model:** a call that fails or takes over 12 seconds by default falls back to the store's wording. The reply is shown only after the whole answer has passed the checks, which adds a wait.
- **Tests:** shade matching, subscription rules, ten fixed guide cases, and a browser walk at 390 pixels wide that runs axe.
- **Not included:** real payments, a database, shipping or real salons.
