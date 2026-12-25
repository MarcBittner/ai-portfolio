# Claims and where they are proven

- "Of 12 suspended runs, 6 can move, 4 must be asked again and 2 already paid the old amount." | test/upgrade.test.ts:34 | npm test, and read on the page
- "Finance had agreed to $944, version 4 would pay $472, so the old yes is refused." | test/upgrade.test.ts:65 | npm test (order A-7148: 11,800 at 20% less 12% is 944, at the contract rate of 16% it is 472), and pressed both buttons
- "A yes belongs to what was shown." | server/compare.ts:75 | npm test
- "If a payment went out and the new version would pay another amount, the run finishes on the version that paid." | test/compare.test.ts:70 | npm test
- "The move does what was checked." | server/upgrade.ts:46 | npm test
- "A run whose outside action may be out already takes no answer until its move is finished." | test/upgrade.test.ts:110 | npm test: kill the worker, then answer the run and move the date past its window
- "A crash costs a repeated call, not a repeated payment." | test/upgrade.test.ts:44 | npm test: the worker process is killed with SIGKILL after the call and before the commit
- "The model only finds a number." | server/reader.ts:20 | npm test, with a stand-in model, a wrong quote, an error and a dead address
