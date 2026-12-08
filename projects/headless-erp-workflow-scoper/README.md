# headless-erp-workflow-scoper

A customer describes how they want their orders handled, in a couple of plain sentences. Someone on the implementation team has to turn that into rules, work out what was left unsaid, and check it does what the customer meant. This demo does that first pass.

You pick a sample ask (or type your own). A model proposes workflow rules, code checks every proposed rule against the text of the ask, and the surviving rules run on eight synthetic orders. The same data is available through a real GraphQL API, where you can approve a held order.

**Live:** https://headless-erp-workflow-scoper.demo.tanglement.ai

## Try it (about three minutes)

1. Open the page and pick *Wholesale credit hold and invoice sync*, then press **Scope it**. The first model call on a new ask can take up to a minute on the shared CPU model; the three sample asks are pre-cached and answer in about a second.
2. Read the **Rules** table. Each rule is one line (`trigger | conditions | action | arg`) with the sentence it came from. Open *Raw model reply*: the small model's answer is shown as it came, and any line that invents an action, an argument or a number that is not in the ask appears under *Rejected model lines*.
3. The **seed orders** table shows what the rules did: three wholesale orders are on hold for finance, one wholesale order is untouched, web orders are unaffected.
4. In **GraphQL**, press **Run query**, then **Approve first held order**. The mutation clears the hold; run the query again to see the new status.
5. Try *Canadian orders and duties*: the duties line is computed in code (8% flat, a stated simplification) and the page lists **questions to ask the customer**, such as which destinations owe duties.
6. Type a vague ask ("make the ERP feel faster"). No rule is produced and nothing is guessed.
7. Open **Productize**: each rule is matched to a reusable module or marked as bespoke.
8. Open the **Eval** tab for the extraction numbers and the model-output guard cases.

## Why it is built this way

- **Code decides, the model suggests.** A deterministic parser reads thresholds, channels, countries and the accounting system. The model's rules are accepted only when they use the fixed vocabulary of triggers, actions and arguments, and only when every number in them appears in the ask. A wrong model never changes what the code found.
- **Honest labels.** The page shows which model tier answered and says plainly when none of its lines were usable.
- **Open questions are code, not guesses.** A hold with no minimum value, an invoice with no named ledger or a rule with no channel produces a question for the customer.
- **Small on purpose.** One container, in-memory state per browser session, no database.

## Technical details

- TypeScript on Node 20, no web framework. API: `GET /health`, `POST /api/scope`, `POST /api/graphql`, `GET /api/eval`. The GraphQL layer is graphql-js with a hand-written schema (`orders`, `order`, `rules`, `decideHold`); queries are capped at 4,000 characters and state is isolated per `x-session` header.
- Model access goes through the shared llm-gateway (`LLM_GATEWAY_URL`), temperature 0, 110 tokens; without the variable the model option is disabled and only the parser runs.
- Rule vocabulary: triggers `order.placed`, `order.shipped`, `invoice.overdue`; actions `hold_for_approval`, `post_invoice`, `add_line`, `notify`, `create_shipment`.
- Eval (`npm run eval`): ten labelled asks, per-action precision, recall and F1 for the parser (overall F1 0.917; gate 0.80). Two phrasings are missed on purpose ("over 10k", "once goods leave the dock"): they are the cases the model path exists for. The asks were written by the author, so this is a regression gate, not a claim about unseen text. Five scripted model replies check the guard: valid lines pass, an invented action, number or argument is rejected, prose is ignored.
- Seed data is fictional. Duties are a flat 8%; shipping, invoicing and notifications are simulated, no external system is called.
- Tests: `npm test` (14 tests: parser, guard, engine, GraphQL, HTTP). Deploy contract: `Dockerfile`, `$PORT`, `oracle.conf` (192 MB).
