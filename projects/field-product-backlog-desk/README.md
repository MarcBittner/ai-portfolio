# field-product-backlog-desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://field-product-backlog-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

The engineer who owns a public-sector product line has to watch the work being done, keep apart the four people who
say what the product should be, fit a backlog inside dated commitments, and take each item from concept to iteration.
This desk does that for one invented product: an offline inspection record assistant for flight-line maintenance.

![The desk](docs/screen.png)

## Try it (about three minutes)

1. **Workflow visit.** Press *Use a sample quote*, *Who said this?*, then *Record it*. The quote is attached to a step of the shift and to a backlog item.
2. **Backlog.** Set capacity to 4. Both commitments (the field demo and the authorization package) turn to at risk.
3. **Stage gate.** Press *Move to demo*. The item is held: there is no evaluation run with the network off. Type one and press again.
4. **Shared view.** Press *Show BACKLOG.md*. The same file is committed here: [BACKLOG.md](BACKLOG.md).

## The rules

- **Four roles, kept apart.** End user, mission owner, buyer and authorizing official. A suggestion is made from the words of the quote and a person can change it.
- **The end user's shift sets the value.** Minutes per shift at the steps the user spoke about, plus a weight when the mission owner cares, divided by points. A buyer's wish alone scores zero and is flagged.
- **Commitments come first.** An item with a date pulls what it depends on ahead of higher-scoring work, and the page says when a date will be missed.
- **Gates need evidence.** Spec needs a user (or authorizer) requirement, prototype an acceptance test, build a user trial, demo an evaluation with the network off, production a sponsor and the authorizing official's decision, iteration field feedback.

## Technical details

- TypeScript throughout: a Node HTTP server with no server framework, and a React page built by Vite. The server keeps no state.
- Runs with no outside calls. If `LOCAL_MODEL_URL` points at an Ollama-compatible server, it is asked for the role first; anything other than one of the four names, or no answer in 4 seconds, falls back to the rules. The hosted demo has no model and uses the rules.
- `npm run eval` scores the role rules on 16 written sentences, per role, and fails if any role misses more than one. The sentences were written alongside the rules, so it guards against regressions and does not measure accuracy on real interviews.
- `npm test` covers the ordering, the gates, the fallbacks, the HTTP input checks and that BACKLOG.md is current (`npm run backlog` rewrites it).
- Run it: `npm ci && npm run build && npm start`, then open http://localhost:8080. All people, units and figures are invented.
