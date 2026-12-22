# field-product-backlog-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://field-product-backlog-desk-demo.tanglement.dev

![field visit notes and a backlog with two commitments at risk](docs/screenshot.png)

A product engineer watches maintenance crews work, hears four different kinds of people, and has to decide what to build first. This desk turns those visit notes into an ordered backlog that keeps promised dates visible and will not move work forward without evidence. All people, units and figures are invented.

## Try it
1. Under **Workflow visit**, press **Use a sample quote**, then **Who said this?**, then **Record it**. The quote is attached to a step of the shift and to a backlog item.
2. Set **Capacity, points a week** to 4. Both commitments turn to **at risk**.
3. Press **Move to demo**. The item is held: an evaluation run with the network off is missing.
4. Type a result into the **Evidence for demo** box and press **Move to demo** again. The item moves.
5. Press **Show BACKLOG.md**: the same backlog as a shared file ([BACKLOG.md](BACKLOG.md)).

## Why it is built this way
- The end user, mission owner, buyer and authorizing official are kept apart, because they want different things and only some of them use the product.
- Value comes from minutes in the user's shift. A wish from the buyer alone scores zero and is flagged.
- Work needed for a dated commitment goes ahead of higher-scoring work, and the page says when a date will be missed.
- Each stage gate needs named evidence, so authorization is planned from the start.

## Technical details
- TypeScript throughout: a Node HTTP server with no server framework and a React page built with Vite. The server keeps no state.
- Makes no outside calls by default. If `LOCAL_MODEL_URL` points at an Ollama-compatible server, it is asked for the speaker's role; otherwise written rules decide.
- `npm run eval` scores those rules on 16 written sentences. They were written alongside the rules, so this guards against regressions and does not measure accuracy on real interviews.
- `npm test` covers ordering, gates, the model fallback, input checks and that BACKLOG.md is current.
- Not included: saved data, sign-in, a tracker integration.

```sh
cd projects/field-product-backlog-desk && docker build -t field-product-backlog-desk . && docker run -p 8080:8080 field-product-backlog-desk
```
