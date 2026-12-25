# Claims

- "A sign-up decision comes with reasons." | src/kyc.ts:14 | npm test; live clean and expired-passport applicants showed reasons
- "A large payment waits for a person." | src/desk.ts:86 | live 3000 send was held, then approved; npm test
- "The same payment key does not charge twice." | src/desk.ts:70 | live Send twice returned PAY-002 again; read pay()
- "Balances are whole cents." | src/domain.ts:64 | read toMinor and quote()
- "Money: a new account starts with 10,000 US dollars." | src/desk.ts:12 | live account message showed 10,000.00 USD
- "Currencies are USD, EUR, MYR, SGD and THB, at fixed sample rates with a 0.6 percent spread between different currencies." | src/domain.ts:6 | live quote showed 0.6% spread
- "A new account starts with 10,000 US dollars." | src/desk.ts:12 | live
- "If the balance covers a payment but it converts to more than 2,000 US dollars in whole cents, or would take the settled total above 5,000, it is held and the balance does not move until approval." | src/ledger.ts:9 | npm test hold tests

## Not run

- Container build.
- Reject button on the live page: covered by npm test.

## Pictures

Pending.
