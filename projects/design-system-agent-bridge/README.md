# Design System Agent Bridge

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://design-system-agent-bridge.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![MCP](https://img.shields.io/badge/MCP-000000?logo=modelcontextprotocol&logoColor=white)](https://modelcontextprotocol.io/)

A company's buttons, fields and colours are meant to be reused, but AI coding tools often pick
an old button or a colour that is slightly off. This app describes the parts in a form such
tools can read, checks a design against them, and ranks what the people using them ask for.

**Live demo: [design-system-agent-bridge.demo.tanglement.ai](https://design-system-agent-bridge.demo.tanglement.ai)**

All components, colours, designs and requests are invented.

![The readiness score, the gaps per component, and an answer from the MCP server](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-system-agent-bridge/docs/main.webp)

## Try it

1. On **1 · Readable by agents**, read the score, 93%. Below it, two components have gaps, such as Tooltip with no description.
2. Press **Ask the MCP server**. The full record for the button appears: allowed values, colours, accessibility notes and an example.
3. Open **2 · Figma to React**, choose **Checkout (drifted)** and press **Map to React**. You see the page as React code, "2 components mapped", and 5 findings with a fix where there is one.
4. Choose **Booking card (clean)** and press **Map to React** again. It maps 4 components with 0 findings.
5. Open **3 · Office hours queue**, set **Days available** to 1 and press **Rank**. One request is marked "ship" and the rest "later".

## Screens

| Screen | What it does |
|---|---|
| Readable by agents | Scores how complete each component's record is, lists the gaps, and calls the MCP server |
| Figma to React | Turns a sample design tree into React code and reports what does not fit |
| Office hours queue | Orders requests by teams reached times severity per day of work, and marks what fits the days you have |

## Why it is built this way

- **An unknown component is reported, not made up.** If a design uses a part that is not in the list, the code gets a comment in its place and the finding says to build it or pick one. The limit: matching is by name and known aliases, so a different part with a known name is accepted.
- **Old parts are replaced by their successor.** The deprecated button becomes the current one, and its size setting is carried over. The limit: the other settings on the old button are dropped without a finding.
- **A wrong value is left out of the code.** The variant "Secondary" is not in the allowed list, so it is removed and the finding suggests "secondary". The limit: you apply the fix yourself, and until then the button falls back to its default look.
- **Colours are compared with the named ones.** An off colour gets the nearest named colour and the distance to it. The limit: this covers frames and shapes. A colour set on a component itself is not checked.
- **Agents and people read one source.** The page, the MCP tools and `/llms.txt` come from the same component list. The limit: the score says whether a field is filled in, not whether the text is good.

![A booking card from Figma next to the React code made from it, with no findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-system-agent-bridge/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] -->|JSON| H[Node HTTP server]
  A[AI coding tool] -->|MCP, POST /mcp| H
  A -->|/llms.txt| H
  H --> M[Design mapper]
  H --> Q[Request ranking]
  H --> R[(Component and colour list in code)]
  M --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node's own HTTP server, with no web framework |
| Page | One HTML file with its own script, `public/index.html` |
| Agent access | MCP messages, handled by `src/mcp.ts` without a library |
| Tests | Node's test runner |

There is no database, and the app calls no AI model.

## Run it

Needs Node 22.

```bash
npm ci
npm test        # compiles, then runs the tests
npm start       # http://localhost:8080
```

To ask the MCP server from another terminal:

```bash
curl -s localhost:8080/mcp -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

## Technical details

- **MCP:** the server answers `initialize`, `tools/list` and `tools/call`, with five tools: `list_components`, `get_component`, `find_component_for_figma_name`, `nearest_token` and `map_figma_sample`. A failed tool call comes back with `isError: true`. Other methods, notifications included, get error `-32601`.
- **Names:** `Button/Primary/Large` is read as Button. Only the part before the first slash counts, so the variant in the name is ignored.
- **Distance:** colours are compared as points in red, green and blue.
- **Your own design:** `POST /api/map` also takes a design tree in the format of `src/figma.ts`.
- **Privacy:** there is no login and nothing is stored. A tree you send is mapped and forgotten.
- **Limits:** request bodies over about 50 KB are refused. The day budget must be from 1 to 30.
- **Tests:** eight tests cover the score, both sample designs, name matching, the MCP answers, the text index and the ranking.
- **Not included:** a connection to Figma, the real component library, sign-in, or an AI model that writes the code.
