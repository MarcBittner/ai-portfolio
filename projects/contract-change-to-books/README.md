# contract-change-to-books

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://contract-change-to-books-demo.tanglement.dev

![main screen](docs/screenshot.png)

A software company sells more seats to a customer in the middle of a paid year. The change is signed in October but starts in September, and September is already closed. Now the contract, the invoice, the bank and the books each show a different number, and someone has to repair that by hand. This demo bills the change, matches the customer's payment and closes the month, and shows after every step which numbers agree and why any do not. All data is invented.

## Try it

1. Press **Reset sample data**. *Signed contract value* is $2,110.68 above the ledger. In *Revenue by month*, $295.89 belongs to September, which is closed, so it moves to October. Change **Seats added** or **Starts on** and every number follows. Press **Reset sample data** again to get the amounts below.
2. Press **Post the change**. Invoice INV-1003 goes out for $2,110.68. The customer's wire of $3,935.68 arrives, and it fits no single invoice.
3. Press **Ask the agent to match it**. It proposes INV-1002, INV-1003 and a $25.00 bank fee, and says whether a model or a rule wrote the answer.
4. Press **Post, but crash halfway**. Two invoice payments are written, then the posting stops and both are undone. Press **Approve and post** and it goes through once.
5. Press **Close October**. All four numbers agree and the $295.89 is in October's revenue. **Bank sends the wire again** adds nothing.

## Why it is built this way

- A closed month is never edited. Each close posts what the contract has earned so far, less what the ledger already has. A late change therefore lands in the open month without a special case.
- The database protects the ledger, not only the code. Triggers refuse entries in a closed month and refuse any change to an old entry.
- The close compares contract, invoices and bank with the ledger. If one cent is off, the whole close is undone and the month stays open.
- The agent proposes and code decides. One check covers matches from the model, the rule and a person: the invoices are open, the fee is $50 or less, and the amounts add up to the wire.

## Technical details

- TypeScript, SvelteKit and Svelte 5, running on Bun with its built-in SQLite. Money is whole cents.
- The accounting is in `src/lib/server/books.ts`, the day-by-day revenue in `schedule.ts`, and the matching in `matching.ts` and `agent.ts`. The pages and API routes only call them.
- Set `LLM_GATEWAY_URL` to an OpenAI-compatible address to have a model propose the match. Without it, or when its answer fails the check, a rule searches the open invoices.
- Tests cover late changes, rounding, the halfway stop and retry, repeated wires, refused matches, a close with numbers that disagree, and bad model answers.
- Not included: seat reductions and credit notes, refunds, tax, more than one currency or customer, a real bank or payment provider, and sign-in. The data is in memory, shared by all visitors, and starts fresh after a restart.

```sh
docker build -t contract-change-to-books . && docker run -p 8080:8080 contract-change-to-books
```
