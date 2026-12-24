# What backs the README

For the reviewer. Each line: the sentence, where the code does it, what was run on a local copy and what came out.

- "Filters are applied before ranking." | projects/research-index-cost-planner/src/rdplan/store.py:203 | 276 made-up filtered searches of two words, compared with ranking the full index and filtering after it: same records, same order, 0 differences. Ranking a short list first came up short in 158 of the 276. 60 more searches through the API: no record broke its filter.
- "The page says why it chose a way." | projects/research-index-cost-planner/src/rdplan/planner.py:9 | Search words with and without filters: filter first. No words: database. Break attempt: a search where the short list would have been cheaper still filtered first, so the README says that costs are not compared.
- "An outage gives a weaker answer, not an error." | projects/research-index-cost-planner/src/rdplan/planner.py:42 | Switched the index off: seven records instead of eight, in citation order, marked "Degraded answer". Asking for the index by name fell back too. The comparison shows an error on the two rows that need the index.
- "Sending a batch twice does not make copies." | projects/research-index-cost-planner/src/rdplan/store.py:131 | Pressed the button twice: 3 accepted, then 0 accepted and 3 updated; 6,003 records both times. The bad ones were set aside twice, 6 in total.
- "Cost is counted from the work done." | projects/research-index-cost-planner/src/rdplan/store.py:14 | Comparison: 424, 103.3 and 99.7 units from rows and entries read.
- "Filtering first finds eight records." | projects/research-index-cost-planner/src/rdplan/store.py:203 | Pressed button 2: returned 8.
- "Ranking first and filtering after finds one of those eight." | projects/research-index-cost-planner/src/rdplan/store.py:194 | Pressed button 2: returned 1, share 0.12.
- "The plain database read finds seven and costs about four times as much." | projects/research-index-cost-planner/src/rdplan/store.py:180 | Pressed button 2: returned 7, 424 units against 99.7, which is 4.25 times.
- "**Tests:** 18 tests cover the checks on records, the three ways, the outage, the alerts and the web calls." | projects/research-index-cost-planner/tests/test_store.py:17 | pytest -q: 18 passed.

## Not run

- The live address: this session's network refuses the host. All five steps were done on a local copy in a real browser.

## Pictures

- docs/main.webp and docs/after.webp: pending, taken later by the script.

## Unsure

- Nothing left in the README.
