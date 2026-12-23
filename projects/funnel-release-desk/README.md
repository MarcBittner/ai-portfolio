# funnel-release-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://funnel-release-desk-demo.tanglement.dev

![release desk after a cheaper page was rolled back](docs/screenshot.png)

A merchant who sells straight from ads wants new landing pages and offers fast, but a page that sells more can still earn less. Here an agent drafts the landing page, checkout offer and upsell, and the merchant's own rules decide what may go live. The product, prices and shoppers are invented.

## Try it

1. Leave the goal on **Win more buyers** and press **Draft a new version**. The agent offers a price of $24. **Release checks** shows two failures and **Publish to test traffic** is greyed out.
2. Press **Send failures back to agent**. The price becomes $31 and all six checks pass.
3. Press **Publish to test traffic**. Version 2 sells to more visitors but earns less from each one, so it is rolled back.
4. Choose **Earn more per order**, press **Draft a new version**, then **Publish to test traffic**. Version 3 goes live.
5. Under **Order service** pick **No store platform** and press **Place test order** twice. The second reply says `"replayed": true`.

## Why it is built this way

- Margin, price step, claims, page size and required terms are checked in code. A model cannot talk its way past them.
- A new page is judged on margin per visitor, not on conversion alone.
- The model writes words only. Prices follow fixed rules, and copy that breaks the schema or makes a health claim is replaced by scripted copy that the screen names as such.
- People and agents publish through the same function, so an agent has no shortcut. Agents can publish on their own only when the merchant ticks the box.

## Technical details

- TypeScript throughout: Node and Express REST API, React 18 built with Vite, Liquid page templates, SQLite (in memory) for versions and orders, zod schemas at every input.
- `POST /mcp` is a small Model Context Protocol endpoint (JSON-RPC) with `get_funnel`, `check_release` and `publish_canary`. Send an `x-workspace-id` header of 8 or more characters to keep your state between calls.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or if it takes more than 15 seconds, scripted copy is used.
- Tests (Vitest): each release check, a golden-file render of the funnel, the draft, fail and revise loop, rollback, order replay, visitor isolation and the MCP publish rule.
- Not included: sign-in, real store connections (orders return the payload each platform would get), real traffic (a fixed formula that reacts to price only), a drag-and-drop editor. Data resets on restart.

```sh
docker build -t funnel-release-desk . && docker run -p 8080:8080 funnel-release-desk
```
