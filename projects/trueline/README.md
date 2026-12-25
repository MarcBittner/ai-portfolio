# Trueline: check a vendor invoice before paying it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://trueline.demo.tanglement.ai/demo)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Convex](https://img.shields.io/badge/Convex-backend-ee342f)](https://convex.dev)

People who pay invoices can miss a price that crept above the purchase order, or a total that
does not add up. This app reads an invoice, compares each line with the agreed price and a
catalog price, and shows what could be disputed.

**Live demo: [trueline.demo.tanglement.ai/demo](https://trueline.demo.tanglement.ai/demo)**

All vendors, invoices and prices in the demo are invented.

![Three sample invoices with flagged lines and recoverable dollar amounts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trueline/docs/main.webp)

## Try it

1. Open the demo. No sign-in is needed. Invoice INV-1009 is green, and INV-1010 shows three padded lines.
2. Read INV-1011: a total that does not add up, a fee that is on neither list, and a small overcharge.
3. Under **Live extraction**, press **Extract and reconcile**. The two sample lines come back red, with $180.00 and $1,040.00 recoverable. The line above the result says whether a model or the built-in parser read the text. A model reading can take a while.
4. In the text box, change 6240.00 to 5900.00 and press **Extract and reconcile** again. The labor line now says the multiplication and the printed total disagree.

## Screens

| Screen | What it does |
|---|---|
| Home | Explains the steps and links to the demo |
| Demo | Three sample invoices and a box to try your own text |
| Dashboard | Signed in: add invoices and a purchase order |
| Invoice | Signed in: line flags, corrections, **Approve invoice** and **Reject** |
| Evals | Signed in: precision and recall of the flags |
| Diagnostics | Signed in: model timings and an event log |
| Configuration | Signed in: which model reads the text |
| About | Describes how the engine works |

The live demo has no accounts set up, so the signed-in screens do not load there.

## How the AI is kept honest

- **The model reads and the code does the money math.** `reconcile.ts` multiplies quantity by unit price itself and decides the flag and the dollar amount. Limit: a quantity or price that the model misreads is checked as read.
- **A line that matches no purchase order line is not green.** A line matches by item code, or by description when it has no code. An unknown code does not borrow another item's price. Limit: description matching uses shared words, so it can pick the wrong line, and in the workspace a reviewer can accept a rate by hand.
- **Prices above the lower rate are flagged.** More than 3% over is yellow and more than 10% over is red. Limit: rounding can put a price right on a threshold on either side, a smaller overcharge stays green, and an agreed price of zero raises no flag of its own.
- **It runs without a model.** If no model returns lines, a fixed parser reads the text and the page says so. Limit: the parser reads only lines with at least six columns separated by `|`.

![Result of an edited invoice, showing a math error reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trueline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> N[Next.js app]
  N -->|demo text| R[/api/extract/]
  R --> M[Model or built-in parser]
  M --> K[Reconcile code]
  N -->|signed in| C[Convex functions]
  C --> M
  C --> D[(Convex database)]
  A[Clerk sign-in] --> C
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 16, React 19, Tailwind CSS |
| Data | Convex |
| Sign-in | Clerk, optional |
| AI | A local Ollama model, Anthropic, OpenRouter or a shared gateway, in that order in automatic mode |
| Tests | Vitest |

## Run it

Needs Node 22. The demo page runs with no accounts and no keys.

```bash
cd projects/trueline
npm ci
npm test
npm run dev   # then open http://localhost:3000/demo
```

The signed-in workspace also needs a Convex deployment (`npx convex dev`) and Clerk keys, listed in `.env.example`.

## Technical details

- **Privacy:** text typed into the demo box is sent to the model providers that are set up, and if one fails the next may get it. The demo stores no invoices. Do not paste real ones.
- **Limits:** the demo route reads the first 4,000 characters and compares them with the sample purchase order and catalog only. It has no sign-in or call limit of its own.
- **Money:** the recoverable amount counts only a price above the lower rate, not a wrong total.
- **Tenancy:** the workspace takes the organization from the sign-in token, or uses a personal space when the token has none.
- **Data:** the sample invoices, purchase order and catalog are in `convex/lib/demoData.ts`.
- **Tests:** they cover the reconcile rules, the gateway call and the fixed accuracy set in `convex/lib/benchmark.ts`.
- **Not included:** reading PDFs or scans, payments, and links to accounting systems.

More detail: [docs/DETAILS.md](docs/DETAILS.md).
