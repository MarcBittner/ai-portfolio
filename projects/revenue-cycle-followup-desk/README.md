# revenue-cycle-followup-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://revenue-cycle-followup-desk-demo.tanglement.dev

![worklist of unpaid, denied and short-paid claims with open balances](docs/screenshot.png)

A health system's finance office has to chase claims that were denied, paid short or never answered, and later prove which numbers it reported and who did what. The claim data arrives from a separate data platform that can be late or wrong. This desk shows what to chase first, refuses bad data, records every action, and lets a lead certify a snapshot of the numbers. All facilities, payers, people and amounts are invented.

## Try it

1. Press **Reset sample data**. Under **Why money is stuck**, press **CO-197 No prior authorization**, then the first claim number. Press **Take this claim**, then **Send rebill request to billing**. The claim's history shows both actions.
2. Open **Data feeds** and press **Remittance column renamed upstream**. A red banner says the delivery was refused and why. Open **Worklist**: the totals have not moved.
3. In the claim panel type a **Note**, then press **Ask for write-off**. Change **Signed in as** to **J. Chen, lead** and press **Approve write-off**.
4. Open **Certified data**. One check fails, and pressing **Certify snapshot** is refused. Open **Data feeds**, press **A normal delivery**, return and press **Certify snapshot** again. A snapshot appears with its fingerprint. Press **Download CSV**.
5. Open **Audit history** and press **Verify history**. It reports the chain intact and lists the refused attempt too.

## Why it is built this way

- A delivery loads whole or not at all. Half of a new extract mixed with half of an old one gives totals nobody can defend, so the last good data stays on screen with its date.
- Charges and codes are not edited here. The billing system owns them, so the desk sends it a rebill request and keeps the record. Ownership, notes and write-off decisions belong to this application.
- Permissions are decided on the server. A write-off needs a second person, and a refused attempt is written to the history instead of vanishing.
- Certifying stores the exact rows with their SHA-256. Anyone can later check that the file they hold is the one that was signed off.

## Technical details

- React 18 and TypeScript (Vite) on a NestJS 10 REST API, Prisma 6 and PostgreSQL.
- `src/domain/` holds the rules with no framework code: data contracts, claim position, permissions, audit hash chain. `src/domain/platform.ts` stands in for the data platform and builds its deliveries.
- Writes take a database advisory lock and commit together with their audit row. A database trigger refuses updates and deletes on the audit table.
- Tests (`node --test`): the domain rules, and the API against a real PostgreSQL (no token, refused delivery, second-person approval, certification, intact history, trigger).
- Not included: real sign-in (the user picker issues a signed session token with no password), a live data platform connection, AI-written summaries. **Reset sample data** truncates every table, including the history. Data also resets on restart and visitors share it.

```sh
docker build -t followup-desk . && docker run -p 8080:8080 followup-desk
```
