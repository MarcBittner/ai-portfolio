# Claims

- "The log is only added to." | lib/core/book.ex:375 | read post: entries are prepended; mix test 21 passed
- "Money is whole cents, and each transaction has legs that net to zero." | lib/core/book.ex:375 | live invariants; mix test 21 passed
- "One process writes." | lib/core/ledger.ex:1 | read Core.Ledger
- "Changes pass through a single `GenServer`, so two writes cannot interleave." | lib/core/ledger.ex:19 | read handle_call
- "A repeated caller key posts nothing new." | lib/core/book.ex:360 | local app: key reused with another account and amount returned T1 replayed
- "A large transfer waits." | lib/core/book.ex:6 | live: four_eyes 403, then posted
- "Names are typed text with no sign-in, and the hold routes can still capture or release its hold." | lib/core/router.ex:64 | local app: POST /api/holds/H1/capture settled an approval hold
- "Random runs look for broken books." | lib/core/check.ex:8 | mix test: 4 properties passed; live button 9
- "Nine buttons that drive the API and log what came back" | priv/index.html:1 | counted in the live walk
- "Seven checks on the ledger" | lib/core/book.ex:375 | counted in Book.invariants

- "Interest: 4.50% a year on whole cents, with the part of a cent carried forward per account." | lib/core/book.ex:11 | live step 8 accrued 8 and 7 cents; mix test passed

## Not run

- `docker build`: images are not built on this machine.
- Without Docker: `mix deps.get`, `mix test` (21 passed) and `mix run --no-halt` were run.

## Pictures

pending

## Unsure

none
