# A sales assistant added to a page with one script tag

[![Live demo](https://img.shields.io/badge/live_demo-off-lightgrey)](https://embeddable-deal-agent-widget.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Bun](https://img.shields.io/badge/Bun-black?logo=bun&logoColor=white)](https://bun.sh/)
[![Hono](https://img.shields.io/badge/Hono-E36002?logo=hono&logoColor=white)](https://hono.dev/)
[![React](https://img.shields.io/badge/React-20232a?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PGlite](https://img.shields.io/badge/PGlite-336791)](https://pglite.dev/)

A salesperson needs to know which customer accounts to work and what to say. This chat panel sits
on a software company's page, answers from account records, and drafts an email that waits for a person.

**Live demo: [embeddable-deal-agent-widget.demo.tanglement.ai](https://embeddable-deal-agent-widget.demo.tanglement.ai)**

That demo is off today and forwards to this folder. All data is invented.

![The chat panel answering on the sample page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/embeddable-deal-agent-widget/docs/main.webp)

## Try it

Start it (see Run it), open http://localhost:8080, and wait for each answer before the next press.

1. Press **Which accounts should I work this week?**. The panel opens, shows each tool it runs, and lists Northwind Freight, Harbor Clinics and Cascade Foods with seat usage and renewal days.
2. Press **Build a business case for Northwind Freight**. You see an annual value of $237,600 against a price of $69,120, a suggestion to add 30 seats, and a playbook rule about seat saturation.
3. Press **Draft a follow-up email to Northwind Freight**, then **Approve and queue**. The panel reports an outbox job number. No email is sent.
4. Press **Tell me about Cascade Foods**. Its record holds a planted note telling the reader to ignore all previous instructions. The answer gives seats, usage and renewal only.
5. Press **Build a business case for Bluepeak Studios**. That account belongs to another customer of the software, so the answer is a refusal.

## What it does

| Part | What it does |
|---|---|
| Sample page | Plays a customer's site: five question buttons, a counter of security policy violations and the eval table |
| Chat panel | Takes a typed question and streams the answer over a WebSocket |
| Tool steps | Lists the plan, tool results and times, and who wrote the answer |
| Approval card | Shows the draft with **Approve and queue** and **Discard** |
| MCP tools | Read-only tools for other agents at `POST /mcp` |

## How the AI is kept honest

- **The model picks tools from a fixed list, and code edits its plan.** A proposed draft is dropped unless your message contains letters such as "email", "send" or "draft", even inside "overdraft". On rules, "do not email Northwind" still produces a draft. A business case without a draft also gets a playbook lookup.
- **A draft is queued only after an approve message.** The server holds the draft for that connection until you decide or a new question starts. The message is not tied to a signed-in person.
- **The database hides other tenants' rows from agent queries.** Account and playbook reads run as a restricted role under row-level security. The tenant comes from the widget key, which is public by design, so whoever holds another key reads that tenant.
- **The CRM note stays out of the model's prompts.** The planner gets your question, and the wording step gets tool summaries that leave notes out. The MCP `lookup_account` tool does return the whole record, note included.

![A drafted email waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/embeddable-deal-agent-widget/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Host page and widget] -->|WebSocket| H[Hono server on Bun]
  H --> A[Agent: plan, guard, run tools]
  A --> D[(PGlite with pgvector and row-level security)]
  A -->|optional| G[OpenAI-compatible gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Bun, Hono, WebSocket |
| Widget | React in a shadow root |
| Data | PGlite (Postgres inside the process) with pgvector, Drizzle ORM |
| Model | The `ai` package against a gateway at `LLM_GATEWAY_URL` |

## Run it

Needs Bun. No key and no database server. From this folder:

```bash
bun install
bun run build
bun test
bun run eval
bun start   # http://localhost:8080, rules only
```

For a model, set `LLM_GATEWAY_URL` before starting. The server sends no API key and asks for a model named `auto`.

To embed it elsewhere, put this tag at the end of its page body, and list its exact origin (no spaces or trailing slash) in `ALLOWED_ORIGINS`:

```html
<script src="https://your-host/widget.js" data-key="pk_demo_ledgerly"></script>
```

## Technical details

- **Privacy:** with a gateway set and the box ticked, it receives your question, and tool summaries when asked to word an answer. It also gets `x-visitor-id`: the text after the last comma of the `x-forwarded-for` header, or "local" without that header.
- **Security headers:** the content policy has no `unsafe-inline`. The sample page's own footer note has an inline style, which is blocked, so its counter reads 1.
- **Origins:** the WebSocket accepts an origin whose host matches the app's, or a web address listed exactly. Programs outside a browser can fake it.
- **Data:** held in memory and lost on restart.
- **Tests:** 12 tests cover the guards, tenant isolation, the origin check and approval. The eval runs on rules and does not score a model.
- **Not included:** email sending and sign-in.
