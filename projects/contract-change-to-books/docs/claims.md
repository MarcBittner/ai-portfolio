# Claims and what backs them

- "**Signed contract value** is $2,110.68 above the ledger." | src/lib/server/schedule.ts:30 | by hand: 6 x $1,200 x 107 / 365 = $2,110.68; bun test tests: 'added seats are charged by the day for what is left of the term'
- "Of that, $295.89 belongs to September, which is closed, so it moves to October." | src/lib/server/schedule.ts:37 | by hand: $2,110.68 x 15 / 107 = $295.89; bun test tests: 'a change that starts in a closed month leaves that month alone and catches up in the open one'
- "Invoice INV-1003 goes out for $2,110.68." | src/lib/server/books.ts:111 | pressed in the running container, the ledger shows the entry
- "The customer's wire of $3,935.68 arrives without an invoice number." | src/lib/server/books.ts:49 | by hand: $1,850.00 + $2,110.68 - $25.00 = $3,935.68
- "It proposes INV-1002, INV-1003 and a $25.00 bank fee, and says whether a model or a rule wrote the answer." | tests/agent.test.ts:9 | run without a model and with a stand-in model that answers well, badly, with plain text, with an error, and not at all
- "The four numbers agree, and the $295.89 is in October's revenue." | src/lib/server/books.ts:242 | by hand: $1,019.18 + $611.51 + $295.89 = $1,926.58, the October entry
- "After 12 seconds without an answer, or when the answer fails the check, a rule searches the open invoices." | src/lib/server/agent.ts:29 | a stand-in model that accepts the call and stays silent: the rule answered after 12.0 seconds
- "They are in memory, for the latest 200 visitors who changed something, and start fresh after a restart." | src/lib/server/visitors.ts:3 | bun test tests: tests/visitors.test.ts; 600 visitors against one container with 256 MB: 73 MB used
