# trueline

[![demo](https://img.shields.io/badge/demo-live-43c98a)](https://trueline-8u6x.onrender.com)
[![Next.js](https://img.shields.io/badge/Next.js-16-000?logo=nextdotjs&logoColor=white)](https://nextjs.org)
[![React](https://img.shields.io/badge/React-19-61dafb?logo=react&logoColor=000)](https://react.dev)
[![Convex](https://img.shields.io/badge/Convex-backend-ee342f)](https://convex.dev)

![trueline](docs/screenshot.png)

Invoice line-item verification: an LLM reads the document into JSON, then deterministic TypeScript verifies the math, reconciles against purchase order and catalog rates, and flags recoverable overcharges for human review.

**Live:** https://trueline-8u6x.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open [`/demo`](https://trueline-8u6x.onrender.com/demo): no sign-in, runs the bundled synthetic invoices through the real verify → reconcile → flag code.
2. On the same page, edit the invoice text and press "Extract and reconcile": a model reads the lines (the shared free-LLM gateway when `LLM_GATEWAY_URL` is set, otherwise the deterministic parser), and the line under the result says which one did.
3. Open an invoice and read the flagged lines with their recoverable dollar amounts.
4. Sign in for the full workspace: upload, review, correct, and run the eval.

## Architecture

- **Next.js 16 + React 19** front end; **Convex** backend (queries, mutations, actions, reactive reads).
- **Clerk** JWT auth with orgs; every function derives `orgId` from the identity, so tenants are isolated.
- **LLM extracts, code decides:** `convex/lib/reconcile.ts` is pure and does all arithmetic and flags.
- **Routing:** Ollama / OpenRouter / Anthropic / shared-gateway chain with a deterministic mock fallback (`convex/lib/llm.ts`).
- **Evals:** pinned precision/recall/math-consistency numbers asserted by a vitest test.
- Public `/demo` computes from bundled data with no Convex or Clerk call.

## Run locally

```bash
cd projects/trueline
npm install
npx convex dev     # dev deployment + codegen
npm run dev         # http://localhost:3000
npm test            # vitest
```

## Tests

26 vitest cases (`tests/`); run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (API, data model, routing, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md). Specs: [docs/spec](docs/spec/).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
