# invoice-exception-go-live

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://invoice-exception-go-live-demo.tanglement.dev

![The launch measures, all met, above the test cases that decide them](docs/screenshot.png)

An accounts payable team checks every mismatched supplier invoice by hand against the purchase order, the goods receipt and the contract. This demo puts an agent into that job the careful way: the success measures are written first, the agent cannot pay anything on its own until its tests pass, and a person decides wherever a mistake would cost money. All suppliers, invoices and clauses are invented.

## Try it

1. Press **Reset demo**, then **Run launch tests**. The **Measured** column fills in: the note is read correctly in at least 90% of the 16 cases, and no invoice is paid that should have waited for a person. The first run can take a minute.
2. Press **Launch agent**. The badge changes to **LIVE: agent may clear low-risk invoices**.
3. In **3. Exception queue**, press **Run agent** on INV-4104. It shows **Cleared automatically**, pay $2,680.00, with the contract clause it relied on. Press **Run agent** on INV-4103: the supplier raised the price without an amendment, so it shows **Waiting for a person**. Press **Approve**.
4. In **4. Operate**, press **Verify audit chain**. It reports the chain intact, and the table under the button names who decided each invoice.
5. In **2. Model per step**, change **Read the supplier note with** to **Keyword rules (cheaper, no model)**. The launch is withdrawn. Press **Run launch tests**: the badge shows **BLOCKED: launch tests failed** and **Launch agent** stays off.

The demo is shared, so another visitor's clicks can change what you see. **Reset demo** puts it back.

## Why it is built this way

- The model only says what a supplier's note is about. Amounts come from the order, receipt and contract records, so a persuasive note cannot raise a payment.
- Swapping the model is one line of configuration, and it withdraws the launch. A cheaper model has to pass the same tests before it touches money.
- A change of bank details, a price the contract does not allow, or an amount over $5,000 always goes to a named person.
- If the model fails or gives no clear answer, the invoice is held. It is never guessed.

## Technical details

- Python 3.11 and FastAPI, one static page, one container. State is in memory and resets on restart.
- The note reader calls an OpenAI-compatible endpoint set by `LLM_GATEWAY_URL`. The page names the model that answered. The hosted demo uses a small model on a CPU.
- Clause retrieval is a lookup from the note's label to the clause. There is no vector search.
- The audit trail is append-only in memory, each entry holding the hash of the one before.
- Tests cover the payment rules, the launch gate, an unsafe model being caught, review steps, a model outage and tamper detection. They use a stand-in for the model.
- The prompt was adjusted while looking at the 16 launch cases, so their score does not show how it does on unseen notes. A real engagement would hold back a second set.
- Not included: sign-in, a real ERP connection, a database, sending payments, alerting.

```sh
docker build -t invoice-exception-go-live . && docker run -p 8080:8080 invoice-exception-go-live
```
