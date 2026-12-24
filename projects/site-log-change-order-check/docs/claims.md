# Claims

"Stand-in" means a local fake gateway whose replies were set by hand. Runs were on a local copy.

- "All jobs" | src/sitelog/api.py:52 | name of the page section; it listed the four sample jobs
- "The four sample jobs, checked by rules alone and sorted by money in question" | src/sitelog/api.py:66 | Chromium: Depot, Mill, Harbor, Ridge in that order
- "Twelve labelled cases, with a switch to turn a rule off" | src/sitelog/evals.py:17 | python -m sitelog.evals printed twelve cases, all ok
- "Quantities and sums come from code." | src/sitelog/reader.py:135 | stand-in picked a line; the quantity 5 came from the log text
- "Limit: a quantity written as a word, such as "twelve sheets", is not read." | src/sitelog/reader.py:24 | posted "Hung twelve sheets of drywall": no quantity, NO_QUANTITY
- "The model can place an entry only on an offered line." | src/sitelog/reader.py:120 | stand-in replied 9: entry left unread
- "Limit: a wrong choice among the offered lines is accepted." | src/sitelog/reader.py:120 | two drywall lines, stand-in picked the second: accepted
- "Findings carry line numbers." | src/sitelog/check.py:40 | read add(); Harbor findings showed line numbers
- "Limit: a claim with no work in the log has no log line to show." | src/sitelog/check.py:76 | Harbor fire caulk: "log line none"
- "Approving over a blocking finding needs a reason." | src/sitelog/api.py:95 | approve with no reason and with a padded short reason: 409
- "Findings for too much built, too little built, nothing built and work not on the order are blocking." | src/sitelog/check.py:17 | read BLOCKING
- "The server asks for 15 characters or more, not counting spaces at either end." | src/sitelog/api.py:95 | "  short  " refused; 15 letters accepted
- "Limit: the name and the reason are not verified, and the other findings need no reason." | src/sitelog/api.py:95 | reason "aaaaaaaaaaaaaaa" accepted; duplicate-only job approved with no reason
- "Some deliveries and exact repeats are not added up." | src/sitelog/reader.py:139 | Harbor line 3 (delivery) and line 7 (repeat) not in the totals
- "A line with a quantity that repeats an earlier one, ignoring case and extra spaces, is not added again." | src/sitelog/reader.py:142 | posted the same line with other case and spacing: duplicate
- "Limit: "Unloaded 80 sheets of drywall" counts as installed, "Delivered and hung 50 sheets" is not counted, and two real identical entries count once." | src/sitelog/reader.py:139 | posted that line: kind delivery, not counted
- "So is a line over 240 characters, or more than 80 lines once blank ends are trimmed." | src/sitelog/reader.py:65 | 241 characters and 81 lines: 422 both
- "at most four quantities per check are put to the model or its cache." | src/sitelog/reader.py:172 | read the branch
- "A model reply in an unexpected shape, such as null text, can cause a server error." | src/sitelog/reader.py:115 | stand-in replied null content: status 500
- "So can a gateway address without `http`." | src/sitelog/llm.py:35 | LLM_GATEWAY_URL=localhost9: status 500

## Not run

- The live address: this session's network refuses the host. The Try it steps were run on a local copy in Chromium with no gateway.
- A real model gateway: a local stand-in was used.
- The Dockerfile was not built.
- Python 3.11: run here on a newer Python.

## Pictures

Pending, added later by a script: docs/main.webp, docs/after.webp.

## Unsure

- Nothing kept that was not tried or read in the code.
