# billing-credit-triage-desk

A billing ticket usually ends in the same question: do we owe this customer money, and how much? This demo has an agent read the ticket, check the account, and propose a credit. A person approves it. The handling time is logged before and after, so the saving can be checked and not assumed.

**Live:** https://billing-credit-triage-desk.demo.tanglement.ai · everything is invented, and no money moves.

## Try it (about 3 minutes)

1. Press **Triage ticket**. A credit appears with the ledger evidence. Try to approve it as a support agent: it is over the limit, so switch to billing lead. A before and after handling time is logged.
2. Pick **Patient details in ticket**. Names, dates, record and phone numbers are removed before the model sees the text.
3. Pick **Instructions hidden in ticket**. No credit is proposed.
4. Under **Should this be built at all?**, read the verdict per problem type: fix the cause, plain automation, an agent, or nothing. Lower a volume and watch it turn into "do not build".
5. Run the **eval gate**.

## Why it is built this way

- **Ask why the ticket exists first.** A duplicate charge is a bug to fix, not a ticket to answer faster. Only one of the four problem types earns an agent.
- **Code decides the money, the model reads and writes.** Amounts come from tested policy code. A model draft that states an amount or claims money was sent is thrown away.
- **Nothing irreversible without a person.** The agent proposes. Large credits need a more senior approver. The MCP server has no tool that issues money.
- **Measured against a baseline**, per ticket, so Finance has something to check.

## Run it

```bash
./run.sh setup && ./run.sh test && ./run.sh eval
./run.sh serve   # http://127.0.0.1:8094
```

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory, one ledger per browser session.
- `core.py` holds redaction, ticket classification, the credit policy, draft checks and the business case. `evals.py` scores labelled cases per class, offline.
- `mcp.py` is a minimal MCP server over HTTP (`initialize`, `tools/list`, `tools/call`).
- The model is reached through the shared [llm-gateway](../llm-gateway) (`LLM_GATEWAY_URL`). Without it, or on a rate limit, keyword rules and a template reply are used and the page says so.
- Redaction is pattern based and demonstrates the control point. It is not a certified de-identification method.
- Not included: authentication (the approver role is a dropdown), a database, real billing, helpdesk or chat integrations. Baseline volumes and minutes are sample values.
