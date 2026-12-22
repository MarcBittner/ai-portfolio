# hair-color-shade-storefront

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://hair-color-shade-storefront-demo.tanglement.dev

![shade finder and color guide](docs/screenshot.png)

Buying hair color online goes wrong when the shade is wrong, and some shoppers should not color at home at all. This store helps a shopper find a shade, subscribe to it and manage the deliveries, and sends the risky cases to a salon colorist. The shades, prices and salons are invented, and no payment is taken.

## Try it

1. Press **Show my shades**. Three matches appear, starting with Walnut, each saying why it fits.
2. Press **Walnut**, then **Add to bag**. Type any email in **Email** and press **Place test order**. You get an order number at $27.20.
3. Press **Manage my subscription**, then **Skip next box**. The shipping date moves six weeks and the change is listed.
4. Press **Find my shade**. In **Your question** type `Box dye gave me a rash last time` and press **Ask**. No shade is offered. Press **Book a colorist**, choose a **Time** and press **Book visit**. Your colorist will see the warning.
5. Press **Site checks**, then **Run guide checks**. It reports 10 of 10 passed.

## Why it is built this way

- Rules choose the shades and a language model only explains them. A model cannot talk a shopper into a shade that will not work on their hair.
- The model's answer is checked in full before any of it is shown. An answer that names another shade or promises safety is replaced by the store's own wording, and the screen says so. This adds a short wait.
- Reactions, henna, bleach and lifting old box dye never reach the model. They go straight to a salon booking.
- Pages are rendered on the server, so a shopper on a slow phone sees shades before the JavaScript arrives.

## Technical details

- Vue 3 and TypeScript with Vite: server-side rendering, hydration, Vue Router with a split chunk per page, Pinia.
- Node and Express serve the pages and a small API. The guide answer is streamed with server-sent events.
- Accessibility: labelled controls, a skip link, focus moves to the page heading on navigation, colors held as design tokens.
- **Site checks** shows the Core Web Vitals measured in your own browser.
- Tests: Vitest for matching, subscription rules and ten fixed guide cases. Playwright walks the steps above at 390 px wide and runs axe on the pages it visits.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or if it fails, the store writes the answer itself.
- Not included: real payments, sign-in, a database. Data is kept in memory and resets on restart.

```sh
npm ci && npm run build && npm start   # http://localhost:8080
```
