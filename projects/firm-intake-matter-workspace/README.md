# Firm intake and matter workspace

A multi-tenant web app for law firms. A prospective client's message goes in. Out comes a conflict-checked, deadline-aware engagement-letter draft that a partner approves or sends back. Each firm sees only its own clients, matters and audit trail.

**Live demo:** https://firm-intake-matter-workspace.demo.tanglement.ai (all data is made up)

## Why this fits ZLayt AI's Senior Software Engineer (Full-Stack / AI-Native)

ZLayt AI is building AI-powered workflow software for law firms as a multi-tenant SaaS. This demo is that product shape in miniature: TypeScript on Node with a React front end, REST API, relational database, a language model inside a legal workflow, and tenant isolation, audit and approval rules around it.

## Try it (about three minutes)

1. Sign in as Harbor & Vale LLP, Priya Nair (partner). Press **Suing an existing client**, then **Analyze intake**. The firm already represents Northgate Dental Group, so the draft shows a conflict hit and the letter says it cannot be issued yet.
2. Press **Approve as partner** without a reason. It is refused. Type a written reason of 10 or more characters and approve. A matter is opened and the audit trail records the override and the reason.
3. Switch to Ridgeline Counsel and analyze the same message. No conflict: Ridgeline cannot see Harbor's clients.
4. Press **Deadline is days away** as Ridgeline. The time limit is computed from the matter type and incident date, with days left.
5. Sign in as Sam Ortega (paralegal) at Harbor and try to approve. Only a partner can.

## What it is built around

| Piece | What it does |
|---|---|
| REST API (`src/app.ts`) | Node.js and TypeScript, no framework. Bearer token per user, size limits, JSON errors. |
| Tenant isolation (`src/app.ts`, `src/db.ts`) | Every query carries the firm id taken from the session, never from the request. SQLite through `node:sqlite`, rebuilt on start. |
| Extraction (`src/llm.ts`, `src/rules.ts`) | A language model reads the message through the shared gateway. Built-in rules read it too and fill whatever the model leaves out. The row says which one answered. |
| Rules the model cannot override (`src/rules.ts`) | Conflict check by normalized name against the firm's clients and adverse parties, limitation period by matter type, draft text. |
| Approval (`src/app.ts`) | Partner only. A conflict needs a written reason, which goes to the audit trail. |
| Workspace UI (`web/main.tsx`) | React single-page app over the same API. |

## Why it is built this way

- **The model proposes, code decides.** Its reply is parsed, checked against the allowed matter types and merged under the rules' answer. A refusal, a timeout or bad JSON falls back to the rules and the screen says so.
- **The message is data.** The prompt tells the model not to follow instructions inside it, and nothing the model returns can approve anything.
- **Tenant id comes from the token.** A request for another firm's matter or intake is a 404, covered by a test.
- **Dates are labelled as a demo table.** The limitation periods are made up for the demo, not legal advice.

## Technical details

- Node 22.13 or later, React 18 bundled with esbuild, TypeScript 5.7, `node:test`. The Docker build runs typecheck, tests and the bundle.
- Language model: `LLM_GATEWAY_URL` (OpenAI-compatible). Without it the rules answer alone.
- API: `GET /api/firms` (demo logins), `GET /api/me`, `GET /api/matters`, `GET /api/matters/:id`, `GET|POST /api/intakes`, `POST /api/intakes/:id/approve`, `GET /api/audit`. `GET /health` answers 200.
- Demo tokens are public on purpose; the demo holds no real data.
