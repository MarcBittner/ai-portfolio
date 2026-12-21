# Fundraising feature design review desk

A recurring-gift feature for a nonprofit fundraising product, taken the way a senior engineer takes it: write the design doc, put it through architecture review, revise it, then review the first pull request in a way that teaches. The feature itself runs for real behind it.

**Live demo:** https://fundraising-feature-design-review-demo.tanglement.ai (all data is made up)

## Try it (about 3 minutes)

1. **Review the thin draft.** It has blockers: no failure modes, no privacy section.
2. **Load the revision and review again.** Every finding shows as resolved and the doc is approved. Delete a section and review again to see it come back.
3. **Review the pull request.** Four comments, each with what, why it matters and what to try.
4. **Donate pressed 3 times, no key.** The donor is charged three times.
5. **Same with a key.** Charged once.
6. **40 donors double-submit at once.** Each is counted once.
7. **Make a pledge schedule.** $100.00 over 3 months is 33.34 + 33.33 + 33.33.

## Why it is built this way

- The review rules are written down, so the same doc gets the same findings and the author can fix them without guessing. No model is involved in the findings.
- A comment without a reason is an order. Each comment here carries why and a suggested fix.
- Money is whole cents. The database decides which request is the first one, so a retry cannot record a second gift.

## Technical details

- C# and ASP.NET Core 8 minimal API, xUnit tests, plain HTML front end.
- SQLite stands in for SQL Server so the demo has no server to run. The unique partial index on the submission key and the `BEGIN IMMEDIATE` write lock are the parts that carry over.
- Installments divide whole cents, with the remainder spread over the first installments.

| Route | Does |
|---|---|
| `POST /api/scenarios/{name}` | `retry-unprotected`, `retry-protected`, `rush` |
| `GET /api/pledge?cents=&count=` | Installment schedule |
| `POST /api/design/review` | Reviews a design doc, given the previous round's open findings |
| `POST /api/code/review` | Reviews a code snippet |
| `GET /health` | Health check |

```bash
dotnet run --project src/FundDesk.Api
dotnet test tests/FundDesk.Tests
```
