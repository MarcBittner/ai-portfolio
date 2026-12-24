# retry-safe-invoice-node

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://retry-safe-invoice-node-demo.tanglement.dev

![main screen](docs/screenshot.png)

A company automates "when an order is paid, create the invoice". It works in the demo. In production the accounting system answers late, the shop sends the same message twice, and some customers get billed twice while others get no invoice at all. This demo shows those failures, fixes them with a custom workflow step, and sorts what was learned into notes for the product team. All orders and customers are invented.

## Try it

1. Press **Run as built**. A red banner reads "Not safe to hand over: $2,140 billed twice, $2,775 never invoiced". Open **Execution log** under SO-1002 to see the retry that created the second invoice.
2. Press **Run hardened**. Five orders are invoiced once. SO-1005 appears under **Error queue** because its customer has no tax ID.
3. Type `US-47-2210` into **Customer tax ID** and press **Replay**. The banner turns green: "Ready to hand over: 6 orders, 6 invoices."
4. Press **Write the product note**. Each problem is filed as a one-off fix, a reusable node improvement or a product feature. The line above the note says whether a model or the template wrote it.
5. Set **Idempotency key** to **Customer + amount** and press **Run these settings**. SO-1006, a real second order, is now "Never invoiced".

## Why it is built this way

- The step claims the order ID before it calls the accounting system. Two copies of one message can run at the same moment, so "check, then create" is not enough.
- After a timeout it looks the order up before trying again. A timeout does not say whether the invoice was written, and this accounting system cannot reject a repeat by itself.
- A claim is released only when nothing was created. If the outcome is unknown, the claim stays, so a replay cannot bill again.
- The result is judged by comparing shop orders with the ledger, not by whether executions ended without an error.

## Technical details

- TypeScript on Node 22, no runtime dependencies. The screen is Vue 3, built with Vite.
- `src/node.ts` is the custom node: it declares its settings and works only through the context handed to it (`src/contract.ts`). The screen builds its setting lists from that declaration.
- `src/erp.ts` is a fake accounting system on a local port. The node calls it over real HTTP with a real timeout, and it really answers 429 with `Retry-After`.
- "Run as built" is the same node with its default settings: three tries back to back, no key, no error queue.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint for the product note. Code checks that every finding is present, filed under the right class, with no invented order or amount. The check does not judge the wording of the reasons. Without a model, or when the draft fails, a template is used.
- The four findings are written for this sample day. They are not detected from arbitrary logs.
- Tests (Vitest): each setting against the fake system, replay, double replay, the note check and fallback, and the API's refusals.
- Not included: sign-in, a durable claim store (claims and the queue live in memory, a real deployment needs a unique insert in a database), stored credentials, and packaging for a specific workflow product.

```sh
docker build -t retry-safe-invoice-node . && docker run -p 8080:8080 retry-safe-invoice-node
```
