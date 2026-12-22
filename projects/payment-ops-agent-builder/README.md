# payment-ops-agent-builder

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://payment-ops-agent-builder-demo.tanglement.dev

![playbook, test results and queue](docs/screenshot.png)

A payments operations team investigates double charges, matches payouts to the bank, reviews flagged payments and checks new merchants. Here the team writes that work down as a playbook, tests it on cases already solved, and only then lets an agent work the queue. All customers, payments and systems are invented.

## Try it

1. On **Payment investigation**, press **Run test cases**. It says **3 of 4 pass**. Under INV-102 the agent would refund a card hold that was never a charge. **Show steps** shows what it read.
2. Under **New rule** pick `captured charges`, `is`, type `1`. Then pick `open authorizations`, `at least`, type `1`. Set **then** to **Explain the card hold** and press **Add rule at top**.
3. Press **Run test cases** again: **4 of 4 pass**. Press **Publish agent**.
4. Press **Run agent on the queue**. INV-201 is done. INV-203 is **needs approval**, because $2,400.00 is over the team limit. Press **Approve action**.
5. Look at **Writes sent to your systems**: one refund for each double charge, none for the card hold. **Write case note** on any case gives a short summary.

The tabs at the top switch to reconciliation, fraud review and underwriting.

## Why it is built this way

- The team owns the playbook, so ops staff can change how the agent behaves without an engineer.
- Publishing needs every solved case to pass on that exact playbook. An edit after the test blocks it until the test runs again.
- Money and credit decisions have limits in code that a playbook cannot remove. Anything over the limit waits, and each case can write only once per operation.
- Rules decide and the language model only summarises. A summary that adds a number, denies something or offers an opinion is replaced by a plain template.

## Technical details

- Python 3.11 and FastAPI, one page of plain JavaScript. REST API at `/docs`.
- `connectors.py` holds the tool list for the processor, ledger, bank, support desk and data warehouse. Each read returns facts plus a line of evidence. In a real deployment each one calls the customer's API.
- `playbook.py` validates lookups, rules and limits. `agent.py` runs the tools, applies the first matching rule, then the guardrails.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- State is held in memory, one workspace per browser tab, and is lost on restart.
- Tests (pytest) cover the failing case, the publish gate, approval and repeat approval, the limit ceiling, tool scope and the note check.
- Not included: real system connections, sign-in, a database, rules with "or".

```sh
docker build -t payment-ops-agent-builder . && docker run -p 8080:8080 payment-ops-agent-builder
```
