# Claims

Each line quotes the README, names the code behind it, and says what was run against the app or its code.

- "**The model writes words, and code does the sums.** Sizes, dates, values and categories are worked out before the model is asked. It gets eight finished facts. The planning figures behind them are invented." | src/pursuitdesk/ai.py:17 | Read the request a local stand-in gateway received: eight fact lines and the reader. Categories and totals did not change with any reply.
- "**A draft with a figure from elsewhere is thrown out.** Code compares each number with the deal sheet. It reads digits, so a figure written as a word is not seen. It compares the number and not its meaning: "Payback in 48 months" passed in a test, because 48 is the site's megawatts." | src/pursuitdesk/ai.py:43 | Stand-in reply with "$999M" was rejected in the page. "Payback in 48 months." was accepted, which is the limit named.
- "**A draft that speaks as if the modules exist is thrown out.** Words such as "installed" and "already" trigger it. This is a short word list, so "up and running today" passed in a test." | src/pursuitdesk/ai.py:37 | "We have installed 3 modules." was rejected. "The modules are up and running today with 48 MW." was accepted.
- "**The desk still answers without a model.** If no model replies, or a draft fails, you get a standard brief built from the same facts. The page names the source and the reason." | src/pursuitdesk/ai.py:86 | Stand-in answered HTTP 500, then no gateway set: "Standard brief (no model)" with "Model unavailable" both times.
- "**The supported category comes from evidence, not from the call.** "Commit" needs eight confirmed points and power within 12 months. The desk does not judge the note: any three words confirm a point." | src/pursuitdesk/rules.py:37 | Recorded two notes on Cierzo in the page: supported went to "Commit" while the call stayed the same. A note of three random words also confirmed a point.
- "Three of six accounts are called too high." | src/pursuitdesk/rules.py:82 | Read the totals after a reset: 3 of 6.
- "The team calls $2,179M as "Commit", and the evidence supports $998M." | src/pursuitdesk/rules.py:80 | Read the totals after a reset: $2,179M called, $998M supported.
- "First compute takes 7 months, against 30 for a conventional campus." | src/pursuitdesk/rules.py:23 | Opened the account: 7 months and 30 months.
- "The account now supports "Commit", and the supported total rises to $1,732M." | src/pursuitdesk/rules.py:38 | Did step 3 in the page: Commit, supported total $1,732M.
- "The desk answers "Cannot quote", because the site's power holds five modules." | src/pursuitdesk/rules.py:62 | Did step 4 in the page: "holds 5 modules, not 6". A brief was refused in that state.
- "**Forecast weights:** 10% for "Pipeline", 35% for "Best case" and 80% for "Commit"." | src/pursuitdesk/rules.py:13 | Read WEIGHT: 0.10, 0.35 and 0.80. The weighted total after a reset is $1,680M.

## Not run

- The live address: this session's network refuses it. All five steps were done in Chromium against the app started locally with the printed commands (on another port).
- A real model: no gateway is reachable from here. A local stand-in gateway gave the replies listed above.
- `pytest -q`: 9 passed.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later by a script.

## Unsure

Nothing left in the README.
