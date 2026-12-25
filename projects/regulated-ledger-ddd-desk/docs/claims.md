# Claims

Run on a local copy under the .NET 8 SDK container, and the four buttons on the live address.

- "**An account needs a verified customer.**" | src/LedgerDomain.Api/Domain.cs:93 | open before verify: KYC-1; second decision: KYC-2
- "**A large transfer waits for a second name.**" | src/LedgerDomain.Api/Domain.cs:166 | requester "teller": "Teller" refused GOV-1; "teller " and an empty name accepted
- "**Three deposits just under the line freeze the account.**" | src/LedgerDomain.Api/Domain.cs:110 | deposits 9000, 9999.99, 9500: frozen; next deposit refused ACC-1
- "Deposits from 9000 up to under 10000 are counted over 24 hours, incoming transfers included." | src/LedgerDomain.Api/Domain.cs:110 | read; a transfer deposits through the same method
- "**A changed audit detail is reported.**" | src/LedgerDomain.Api/Domain.cs:197 | script 4: chain broken at entry 5
- "At 10000 or more, an approver name equal to the requester's, ignoring case, is refused." | src/LedgerDomain.Api/Domain.cs:166 | transfer of exactly 10000 needed a second name
- "**Refusals:** a rule broken by a direct KYC, account or transfer call returns HTTP 422 with a rule id and a message." | src/LedgerDomain.Api/Program.cs:15 | every refused call in the probes returned 422

## Not run

- None.

## Pictures

- pending

## Unsure

- None.
