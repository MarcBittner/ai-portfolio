# thesis-basket-runner

![thesis-basket-runner](docs/screenshot.png)

You type what you believe about the world. A model turns it into a weighted basket of companies, code enforces the limits, you approve it, and the orders go to a paper broker that fails on purpose. A weekday check then keeps the basket running.

The point of the project is the middle part: how to let a model suggest what to do with money while code decides what actually happens, and how to place orders that stay correct when a request times out, a process dies, or nobody knows whether an order went through.

**Live:** https://thesis-basket-runner.demo.tanglement.ai. Every company, price and dollar is invented. This is not investment advice and nothing connects to a real broker.

## Try this (about 3 minutes)

1. Press **Sample: one that must be refused**, then **Build the basket**. Code refuses before any model is called.
2. Press **Sample: power for AI**, then **Build the basket**. The label says who picked what. A small CPU model can take a minute the first time.
3. **Approve this basket**, then **Run: process crashes mid-order**. The page shows what a plain retry loop does with the same failure: duplicate orders and an overspent account.
4. Press **Resume**. The order that went through unrecorded is found at the broker and not sent again.
5. Press **Run the next weekday check** twice. The second one brings news about a holding and proposes a rebalance that waits for you.

## Why it is built this way

- **The model proposes, code decides.** Code narrows the list of companies, drops anything excluded or unknown, sets the weights and caps each name at 30%. If the model names too few, keyword rules fill the gap and the page says so.
- **Approval is for one exact basket.** It carries a fingerprint of the weights. If the basket changes, the old approval is worth nothing.
- **Unknown is not failed.** After a timeout or a crash the runner asks the broker whether the order exists before sending it again. If it cannot ask, it stops.
- **The weekday check has a small mandate.** Rebalances of 5% of the account or less go through; anything larger, or anything triggered by news, waits for a person.
- **Outside agents can look, not spend.** The MCP endpoint offers propose and read tools only.

## Run it

```bash
npm install
npm start        # http://localhost:8080, keyword rules only
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai npm start   # with a model
npm test
npm run eval     # exits non-zero if the gate fails
```

## Technical details

TypeScript on Node 22, no runtime dependencies. One page of plain HTML.

| File | What it holds |
|---|---|
| `src/planner.ts` | refusals, theme and exclusion parsing, model prompt, screening, weights |
| `src/executor.ts` | write-ahead order journal, reconcile-then-send, the naive loop used as control |
| `src/broker.ts` | paper broker with injected timeouts, 503s, rejects, partial fills and crashes |
| `src/takes.ts` | approval, order sizing, weekday check, fact check on the model's sentence |
| `src/mcp.ts` | JSON-RPC `initialize`, `tools/list`, `tools/call` at `POST /mcp` |
| `src/eval.ts` | labelled takes plus 500 seeded fault and crash sequences |

**Order flow.** All orders of a run are journalled before the first is sent, sells first. Each has a client order id derived from the run, symbol and side. Before any attempt after the first, the runner looks the id up at the broker. Money is integer cents; quantities are thousandths of a share.

**What the eval does and does not show.** The planner rows run without a model, so they test the code rules, not model quality. The execution rows check three things after every sequence: no duplicate order, journal and broker agree, and the run finishes after enough resumes. The same faults against a plain retry loop produce duplicates in most sequences, which shows the faults are strong enough to matter.

**Limits.** The journal and broker live in memory, so a restart of the server forgets everything; the crash is simulated by abandoning the run. A real system would keep the journal in a database with a unique index on the client order id, rely on the broker rejecting a repeated id (a lookup can race an order still in flight), handle fees, market hours and price movement between approval and fill, and have real authentication.
