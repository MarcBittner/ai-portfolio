# Month-end accrual agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://accrual-close-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)

At month end a finance team has to find the costs that happened but have not been billed, and
book them. This app does that work: it reads two accounting exports and a card feed, posts what
it can prove, and asks a person about the rest. What the person answers becomes that team's process.

**Live demo: [accrual-close-agent-demo.tanglement.dev](https://accrual-close-agent-demo.tanglement.dev)**

All companies, vendors and figures are invented.

![The November close with five questions waiting](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/accrual-close-agent/docs/close.webp)

## Try it

1. Press **Run November close**. One entry is posted and five items are waiting for you.
2. On **Unknown payee "HLX CONSULT GRP"** press **Yes, it is Helix Consulting**. The held Helix accrual is dropped: the card now reads that the $4,050 bill is already in the books.
3. Open each remaining question and answer it: **Accrue $22,800 (last three months)** for Nimbus Cloud, **Do not accrue** for Brightline Media, **Yes, spread it over 12 months** for Watchpost Security. Leave **Remember this for next month** ticked.
4. Press **Close November, open December**, then **Run December close**. Your rules are applied and nothing is left to ask. **Journal and FP&A** shows the reversals and how close November's accruals came: Nimbus Cloud billed $380 more.
5. On **Team process**, type `Ask me about anything over $500`, press **Read it**, then **Apply**. Back on **Close**, costs over $500 wait for you, except where you taught a rule.

Switch **Team** to Cedar Freight to see a stricter process and a likely double bill.

## Screens

| Screen | What it does |
|---|---|
| Close | One card per item: what was posted, what waits, the checks behind each and the source records |
| Source records | Both ledgers and the card feed side by side, with the vendor each name was read as |
| Team process | Posting limit, tolerance, annual bills, watched vendors and the rules learned from answers |
| Journal and FP&A | Balanced journal entries, a CSV download, November's accruals against the bills, expense against budget and a CFO note |
| Activity | What the agent did and what a person decided |

## How the AI is kept honest

The close itself is plain code. A language model is used in one place: reading a controller's
instruction into settings.

- **The agent posts an accrual on its own only with proof and within the limit.** Proof is a contract covering the month, or six months of bills inside the team's tolerance. A rule you taught by answering skips these two tests for that vendor.
- **It holds a vendor's accrual while a look-alike payee is unanswered.** The look-alike test compares first words and letter order, so a name spelled very differently is listed as unknown without holding anything.
- **A model's suggestion is kept only when the sentence supports it.** A number or vendor name has to appear in what you typed. The direction of the annual-bill setting is the model's reading, so you see each change before pressing Apply.
- **It still works without the model.** A pattern-based reader takes over and the page says which one read your sentence.
- **The CFO note is built from the same rows as the budget table.** It states totals and the three largest gaps. It does not explain causes.

![December entries, the check against November's accruals and expense against budget](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/accrual-close-agent/docs/journal.webp)

## Architecture

```mermaid
flowchart LR
  L[Two ledger exports and card feed] --> R[Readers: one record shape]
  R --> E[Close engine: match, dedupe, estimate, decide]
  P[Team policy and rules] --> E
  E -->|proof and within limit| J[Journal entries]
  E -->|otherwise| Q[Question for a person]
  Q -->|answer| P
  I[Instruction in plain words] --> M[Language model] --> C[Code check] -->|person presses Apply| P
  J --> F[Budget table and CFO note]
```

## Stack

| Layer | Choice |
|---|---|
| Front end | React 19 and TypeScript, bundled with esbuild |
| Server | TypeScript on Node 22 with Express 5 |
| State | In server memory, one workspace per visitor |
| Model | An OpenAI-compatible endpoint set in `LLM_GATEWAY_URL` |
| Tests | Node's test runner, over the engine and the HTTP API |

## Run it

Needs Node 22.

```bash
npm ci
npm test
export LLM_GATEWAY_URL=...   # optional
npm start                    # http://localhost:8080
```

## Technical details

- **Privacy:** each visitor gets a random cookie and a separate workspace. The server keeps at most 200 and drops the least recently used. A restart clears them.
- **Limits:** 30 model calls per visitor, 200 characters per instruction.
- **Data:** two teams, their vendors, contracts, budgets, six months of history and two months of records, written in `src/data.ts`.
- **Accounting:** November accruals are reversed in December, and an annual bill moved to prepaid releases one twelfth in December. Amounts are whole cents.
- **Not included:** live connections to an ERP or card provider, revenue close, sign-in, approval roles and a database.
