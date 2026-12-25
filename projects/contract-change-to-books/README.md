# Contract change to books

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://contract-change-to-books-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![SvelteKit](https://img.shields.io/badge/SvelteKit-FF3E00?logo=svelte&logoColor=white)](https://svelte.dev/)
[![Bun](https://img.shields.io/badge/Bun-14151A?logo=bun&logoColor=white)](https://bun.sh/)

A software company sells more seats to a customer in the middle of a paid year. The change is
signed in October but starts in September, and September is already closed. Now the contract
and the books show different numbers, and someone has to repair that by hand. This demo bills
the change, matches the customer's payment and closes the month. After each step it shows
which numbers agree and why the others do not.

**Live demo: [contract-change-to-books-demo.tanglement.dev](https://contract-change-to-books-demo.tanglement.dev)**

The customer, the contract and the payments are invented.

![A signed change that is not billed yet, and the two numbers that differ because of it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contract-change-to-books/docs/screenshot.png)

## Try it

1. The first screen shows a signed change that is not billed. **Signed contract value** is $2,110.68 above the ledger. Of that, $295.89 belongs to September, which is closed, so it moves to October. Change **Seats added** or **Starts on** and the numbers follow. **Reset sample data** brings back the amounts used here.
2. Press **Post the change**. Invoice INV-1003 goes out for $2,110.68. The customer's wire of $3,935.68 arrives without an invoice number.
3. Press **Ask the agent to match it**. It proposes INV-1002, INV-1003 and a $25.00 bank fee, and says whether a model or a rule wrote the answer.
4. Press **Post, but crash halfway**. Two invoice payments are written, then the posting stops and both are undone. Press **Approve and post** and it goes through once.
5. Press **Close October**. The four numbers agree, and the $295.89 is in October's revenue. Press **Bank sends the wire again**: nothing is added.

## What it does

| Part of the screen | What it shows |
|---|---|
| Bill the change | The price of the added seats by the day, before anything is posted |
| Match the wire | The open invoices, the proposed match, and fields to correct it |
| Do the numbers agree | Contract, invoices, bank and earned revenue, each next to the ledger, with the reason for a gap |
| Revenue by month | What each contract line earns, which months are closed, and where the catch-up lands |
| Ledger, newest first | The debits and credits behind the numbers |

## Why it is built this way

- **A closed month stays as reported.** Each close posts what the contract has earned so far, less what the ledger already has, so a late change lands in the open month. The limit: there is no way to reopen a month and restate it.
- **The database guards the ledger too.** Triggers refuse new entries in a closed month and refuse changes to old entries. The limit: they guard entries, not invoices or contract lines.
- **One cent of difference stops the close.** The close compares contract, invoices, bank and earned revenue with the ledger, and undoes itself if one is off. The limit: it finds a gap but does not repair it.
- **The agent proposes, code checks, a person posts.** The same check runs on a match from the model, the rule or a person: the invoices are open, the fee is $50 or less, and the amounts add up to the wire. The limit: a match can add up and still be the wrong one, so the screen says when a second one fits.

![October closed with the late revenue in it, and the four numbers in agreement](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contract-change-to-books/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> K[SvelteKit pages and API routes]
  K --> L[Books: billing, matching, close]
  L --> S[(SQLite ledger with triggers, one per visitor)]
  K --> P[Proposal]
  P -->|if set| G[Language model]
  P -->|otherwise| R[Rule over open invoices]
  G --> C[Check]
  C --> K
  R --> K
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, SvelteKit, Svelte |
| Runtime | Bun |
| Data | SQLite in memory, built into Bun |
| Tests | The test runner of Bun |

## Run it

Needs Docker, or Bun for the second block.

```bash
docker build -t contract-change-to-books .
docker run -p 8080:8080 contract-change-to-books
```

```bash
bun install --frozen-lockfile
bun run test
bun run dev
```

## Technical details

- **Money:** whole cents. Revenue is spread by the day. The running total is rounded, not each month, so the months add up to the contract line.
- **Code:** the accounting is in `src/lib/server/books.ts`, the day count in `schedule.ts`, and the matching in `matching.ts` and `agent.ts`. The API routes only call them.
- **Model:** set `LLM_GATEWAY_URL` to an OpenAI-compatible address, without the `/v1`, and if needed `LLM_MODEL` and `LLM_API_KEY`. After 12 seconds without an answer, or when the answer fails the check, a rule searches the open invoices.
- **Visitors:** each browser gets its own books through a cookie. They are in memory, for the latest 200 visitors who changed something, and start fresh after a restart.
- **Tests:** late changes, rounding, the halfway stop and retry, repeated wires, refused matches, a close that is one cent off, separate visitors, and bad or missing model answers.
- **Not included:** seat reductions and credit notes, refunds, tax, a second customer or currency, a real bank or payment provider, and sign-in.
