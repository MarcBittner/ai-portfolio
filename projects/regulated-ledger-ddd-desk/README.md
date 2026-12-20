# Regulated ledger, modelled with domain-driven design

A small retail-bank core where the compliance rules live inside the domain model, not in the controllers. Built in C# on ASP.NET Core 8.

**Live demo:** https://regulated-ledger-ddd-desk.demo.tanglement.ai (all data is made up)

## What it shows

- **A regulated financial-services domain.** Know-your-customer checks before an account exists, a four-eyes rule on large payments, a structuring check that freezes an account, and an audit trail that proves it was not edited.
- **Domain-driven design on a .NET stack.** Four bounded contexts (Onboarding, Accounts, Payments, Compliance), three aggregate roots (`Customer`, `Account`, `Transfer`), a `Money` value object that cannot hold an invalid amount, and domain events raised by the aggregates.
- **Rules you can name.** Every refusal carries a rule id (KYC-1, KYC-2, ACC-1, ACC-2, GOV-1, GOV-2, AML-1, MONEY-1), and every refusal is itself written to the audit trail.

## Try it (about 3 minutes)

1. Open the live page and press the four buttons in order.
2. "KYC before an account": the account is refused until a different step verifies the customer, and the verdict cannot be changed later.
3. "Four-eyes transfer": 15,000.00 waits for a second person; the requester cannot approve their own transfer.
4. "Structuring deposits freeze the account": three deposits just under 10,000.00 in a day freeze the account and further withdrawals are refused.
5. "Edit the audit trail": after one old entry is changed the hash chain reports the first broken entry.

## Technical details

- C# 12, ASP.NET Core 8 minimal API, plain HTML front end, one container, in-memory store, about 256 MB.
- `Domain.cs`: aggregates, value object, domain events, hash-chained `AuditLog`. `Bank.cs`: application service that loads aggregates, publishes their events to the audit log and records refusals. `Program.cs`: REST endpoints; a `RuleViolation` becomes HTTP 422 with `rule` and `message`.
- Endpoints: `GET /health`, `GET /api/state`, `POST /api/customers`, `/api/customers/{id}/verify`, `/api/accounts`, `/api/accounts/{id}/deposit`, `/api/accounts/{id}/withdraw`, `/api/transfers`, `/api/transfers/{id}/approve`, `/api/scenario/{name}`, `/api/reset`.
- A production version would put the same aggregates behind a SQL Server repository and publish the events to a message bus; the store here is in memory so the demo needs nothing else.
- Run: `dotnet run --project src/LedgerDomain.Api`. Tests: `dotnet test tests/LedgerDomain.Tests`.
