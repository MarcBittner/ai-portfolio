# Store Statement Posting Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://store-statement-posting-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-.NET_8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

After closing time, each store's sales go to head office as one statement. When some sales fail validation, the statement is stuck, and a quick edit can get it through with the wrong numbers.
This desk finds the few causes behind the failed sales, tries each fix on a copy of the day, and posts so that a dropped connection cannot book a sale twice.

**Live demo: [store-statement-posting-desk-demo.tanglement.dev](https://store-statement-posting-desk-demo.tanglement.dev)**

All stores, items, sales and payments are invented.

![Held statements, their causes and two fixes compared](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/store-statement-posting-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The top line says 7 of 10 store statements cannot post. **Second card payment lost in the upload** is open. **Book the gap as a discount** passes validation but is refused, because the receipt and the card settlement say otherwise.
2. Press **Restore the payment from the settlement file**. Statement MIA-1114 is now ready to post.
3. Set **Head office link** to *Drops after the invoice is posted* and press **Post statement**. It stops at *Invoice sales*, not knowing if the invoice went through.
4. Press **Resume posting**. Head office already had the invoice. There is still one invoice voucher, and the store receivable is 0.00.
5. Open the cause about serial **SR-20418**, sold in Seoul. Four fixes pass validation. Only the change to **SR-20481** agrees with the closing scan of the safe.

## What it does

| Part | What it does |
|---|---|
| What to fix first | Causes, ordered by the value that can post after the accepted fix |
| Cause | The tests that fit or were ruled out, the failed sales, and each fix with its effect |
| Statements | State of each store: held, ready, stopped or posted |
| Statement | Posting steps, vouchers at head office, and sales compared with five independent sources |
| Check your own export | Runs the same rules on JSON you paste, edit or open as a file |

The sample day has seven causes: a lost card payment, sales sent twice, sales still on a register, an item not released to a company, missing cash rounding, a wrong serial, and a POS extension that charges engraving without writing the line.

## Why it is built this way

- **Passing validation is not enough.** Every fix is also compared with the receipt journal, card settlement, drawer count, register sale count and closing stock scan. If one disagrees and no other cause explains it, the fix is refused. In your own export, a source you leave out is not compared.
- **One cause, one decision.** Failed sales are grouped by the test that explains the exact gap. In the sample, five rounding failures become one store setting, and no sale is edited.
- **No fit, no guess.** When no test explains the whole difference, the cause says so and offers no fix. Two faults in one payment count as no fit.
- **A retry cannot post twice.** Each step has a fixed key. Head office returns the first voucher for a repeated key, and refuses the same key with other amounts. This needs a ledger that keeps the keys. Here it is simulated.
- **Two people cannot fix the same thing twice.** A fix carries a fingerprint of what the reader saw. If the cause changed or closed, the answer is a conflict and nothing is written. Edits made outside this desk are not covered.

![A resumed statement: head office already had the invoice, so it was not posted again](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/store-statement-posting-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screen] --> A[ASP.NET Core API]
  A --> R[Validation and controls]
  R --> D[Diagnosis and dry run]
  A --> P[Posting steps]
  A --> S[(Desk database)]
  P -->|one key per step| L[(Head office ledger)]
```

## Stack

| Layer | Choice |
|---|---|
| API and rules | C# on .NET 8, ASP.NET Core minimal API |
| Screen | TypeScript, React 19, Vite |
| Data | Two SQLite files, one for the desk and one for the ledger |
| Tests | xUnit, with the API tested through its real HTTP routes |

## Run it

Needs Docker. Then open `http://localhost:8080`.

```bash
docker build -t store-statement-posting-desk .
docker run -p 8080:8080 store-statement-posting-desk
```

Tests need the .NET 8 SDK: `dotnet test tests/StatementDesk.Tests`.

## Technical details

- **Privacy:** there is no sign-in. An export you check is held in memory for that request only.
- **Shared data:** all visitors see the same day. It starts fresh when the app restarts.
- **Limits:** an export can hold 500 sales and 1 MB. One store at a time. Evidence you leave out is named and not compared.
- **Data:** ten stores in seven currencies, with tax inside or on top of the price, built from a fixed seed.
- **Tests:** small days worked out by hand for each cause, wrong fixes that pass validation, fixes that no source can back, lost replies, twenty posts at once, resets while others read and post, stale views and broken exports.
- **Simulated:** head office, the registers and the card processor. The connection failures are chosen on the screen.
- **Not included:** a connection to a real ERP or POS, user roles, partial refunds against an earlier receipt, gift cards, and changing a posted statement.
