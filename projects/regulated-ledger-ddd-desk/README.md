# Regulated ledger desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://regulated-ledger-ddd-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)

A bank has rules about who may open an account, who may approve a large payment and what
to record. This small ledger keeps those rules inside the business objects and lists what
happened, including turned down account and payment actions, in a chained trail.

**Live demo: [regulated-ledger-ddd-desk-demo.tanglement.ai](https://regulated-ledger-ddd-desk-demo.tanglement.ai)**

All customers, officers and amounts are invented.

![The four scripted checks with the audit trail below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/regulated-ledger-ddd-desk/docs/main.webp)

## Try it

1. Press **1. KYC before an account**. The first attempt is refused with KYC-1, the customer is verified, the account opens, and changing the decision is refused with KYC-2.
2. Press **2. Four-eyes transfer**. A transfer of 2,500.00 goes through, one of 15,000.00 waits, the requester's own approval is refused with GOV-1 and another officer's is accepted.
3. Press **3. Structuring deposits freeze the account**. Three deposits of 9,500.00 are accepted, then a withdrawal is refused with ACC-1 and the account shows as frozen.
4. Press **4. Edit the audit trail**. One old entry is changed on purpose, and the page reports the chain broken at that entry.

Each button clears the demo data first.

## What it does

| Part of the page | What it does |
|---|---|
| Four context cards | Onboarding, Accounts, Payments and Compliance |
| Try it: press the buttons in order | Runs a scripted sequence and shows its checks as accepted or refused |
| Audit trail | Each entry with its context, object, event, detail and short hash |
| Current state | Accounts with balance and whether frozen |

## Why it is built this way

- **An account needs a verified customer.** The account object checks this as it is opened, and a second KYC decision is refused. Limit: verifying is a single call, and no documents are checked.
- **A large transfer waits for a second name.** At 10000 or more, an approver name equal to the requester's, ignoring case, is refused. Limit: there is no sign-in, so the requester's name with an added space is accepted as a second person.
- **Three deposits just under the line freeze the account.** Deposits from 9000 up to under 10000 are counted over 24 hours, incoming transfers included. Limit: larger or smaller deposits are not counted, and the demo has no way to unfreeze.
- **A changed audit detail is reported.** Each entry's hash covers its context, object, event, detail and the previous hash. Limit: the time stamp is not covered, and a crafted edit or recomputed later hashes would pass the check.

![A broken chain after one entry was edited](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/regulated-ledger-ddd-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[Web page] -->|HTTP| API[API endpoints]
  API --> Bank[Bank service]
  Bank --> Customer
  Bank --> Account
  Bank --> Transfer
  Bank --> Log[Hash-chained audit log]
```

## Stack

| Part | Used |
|---|---|
| Language | C# |
| Web | ASP.NET Core minimal API, `net8.0` |
| Page | One static HTML file with plain script |
| Storage | `Dictionary` and `List` objects in the running process |
| Tests | xUnit |

## Run it

You need the .NET 8 SDK. From this folder:

```sh
dotnet test tests/LedgerDomain.Tests
dotnet run --project src/LedgerDomain.Api --urls http://localhost:8080
```

Then open http://localhost:8080.

## Technical details

- **Model:** `Customer`, `Account` and `Transfer` are the three aggregate roots. `Money` must be positive with at most two decimals. The aggregates raise events that the bank service appends to the audit log.
- **Refusals:** a rule broken by a direct KYC, account or transfer call returns HTTP 422 with a rule id and a message. Refused KYC, account, deposit, withdrawal and transfer calls are also written to the trail; a blank customer name is turned down without an entry.
- **Data:** everything is lost on restart, and visitors of the live demo share it.
- **Tests:** they cover the KYC rules, the approval rule, the freeze, overdrafts, amounts, the edited trail and the four scripts.
- **Not included:** sign-in, roles, a database, a message bus, interest and statements.
