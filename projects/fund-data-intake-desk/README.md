# fund-data-intake-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://fund-data-intake-desk-demo.tanglement.dev

![received files, fund performance and quarantined rows](docs/screenshot.png)

A private fund investor's performance figures come from files sent by fund administrators. Those files arrive twice, rename their columns and carry bad rows. This demo loads each cashflow once, holds what it cannot trust with a reason, and serves the result to client systems and AI agents without showing anyone another client's numbers. All data is invented.

## Try it

1. Press **Reset sample data**, then **Load September file**. Five rows are new. Note DPI and TVPI under **Fund performance**. Press **Load September file** again: 0 new, 5 already had, and the figures do not move.
2. Press **Load October file**. It is **Held** because `amount` is now `net_amount`, and nothing is loaded. Press **Accept new column and replay** to load its two rows.
3. Press **Load corrections file**, then **Add GBP rates and replay**. One earlier figure is corrected, and the row missing an exchange rate loads. Two bad rows stay in **Quarantined rows** with their reasons.
4. Under **Client GraphQL API**, press **Run query**. **Field usage** shows that this client still calls the deprecated `usd` field. Change **Signed in as** to Cedar Point Endowment and run it again: only its own fund comes back.
5. Sign back in as Alder Ridge Capital. Under **AI agent access**, choose `fund_cashflows` and press **Call tool as agent**: investors appear as references. Choose `investor_names` and the database refuses. Press **Erase LP-02** and see it in the **Audit log**.

## Why it is built this way

- A row is identified by client and transaction id, so a retry is harmless and a changed value is counted as a correction. A file identical to one already loaded is skipped, so an old resend cannot undo a later correction.
- A changed column holds the whole file. Loading the columns that still match would publish figures with money missing. Accepting the new name makes a new contract version that still takes the old one.
- Client separation is PostgreSQL row-level security, and the agent's limit is a column grant. A mistake in a query or a tool cannot widen either one.
- A replaced API field stays, marked deprecated, and is counted per client, so it is removed only when nobody calls it.

## Technical details

- TypeScript on Node 22. PostgreSQL 15 through `pg`, parameterised SQL, row-level security, one transaction per request under a limited role.
- GraphQL at `POST /graphql?client=alder`. MCP tools (`initialize`, `tools/list`, `tools/call`) as stateless JSON-RPC at `POST /mcp?client=alder`. The page is plain TypeScript.
- One Docker image that starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart and visitors share it.
- Tests run against a real PostgreSQL: resend, held file and replay, quarantine, correction, client separation, agent refusal, field usage.
- Not included: sign-in (the client is picked from a list), live source connectors, a warehouse, schema migrations.

```sh
docker build -t fund-data-intake-desk . && docker run -p 8080:8080 fund-data-intake-desk
```
