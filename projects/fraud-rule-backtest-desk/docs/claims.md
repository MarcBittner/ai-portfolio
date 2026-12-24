# Claims, checked against the code

Each quoted sentence is followed by the place in the code and by what was run. "Local run" means the commands under Run it, in a clean copy.

- "A rule is a form, not code. It becomes one SQL window query. Amounts and counts are passed as bound values, and the window is a checked whole number. The limit: a rule covers one transaction type plus an optional cash-out step, so a longer pattern does not fit." | src/ruledesk/rules.py:24 | Backtest reply read: values appear as :min_amount and so on. Break attempt: SQL text as window_hours and as kind both answered 422
- "A new rule is shown beside the live one. Caught accounts, honest accounts alerted and alerts per week come from the same history. The limit: publishing only asks for one caught account. A rule that alerted 300 honest accounts was accepted in our test." | src/ruledesk/api.py:77 | Browser: both columns filled for the four schemes. Break attempt: a rule for any single deposit caught 12, alerted 300 honest accounts and was published
- "Findings point to transactions. The first look is five fixed checks, not a language model. The draft report is built from the flagged checks and the rows they cite. The limit: a check cites at most 8 rows, so a long pattern is shown in part." | src/ruledesk/investigate.py:31 | The 36 scheme accounts were opened and escalated: 36 drafts, each naming only transactions of its own account, 8 rows at most per check
- "The analyst decides. Overruling the recommendation takes a note of at least 10 characters, and a case with no flagged check cannot be escalated. The limit: the note is not judged, and a closed case can be decided again." | src/ruledesk/api.py:108 | Escalating an honest account: 422 without a note, 422 with one. Break attempt: a fraud case closed with ten letters x, then escalated afterwards
- "The table beside 2." | web/src/App.tsx:20 | Browser after Reset: live 0 of 12, draft 12 of 12 with 8 honest
- "Honest accounts alerted drops to 0, and the 12 are still caught." | tests/test_desk.py:39 | Browser: 12 of 12 caught, 0 honest
- "Data: 370 accounts are generated from a fixed seed. 36 of them follow one of the four schemes, and 14 honest cash businesses look similar." | src/ruledesk/data.py:43 | SELECT COUNT(*), COUNT(scheme) FROM accounts gives 370 and 36
- "Data: 370 accounts are generated from a fixed seed. 36 of them follow one of the four schemes, and 14 honest cash businesses look similar." | src/ruledesk/data.py:65 | 12 + 9 + 8 + 7 = 36, same query

## Not run

- The live address: the network of this session refuses the host. The Try it steps were done in Chromium against a local run.
- The container image: no container engine was running here. The README prints no container command.
- The badge and link addresses outside the repository were not opened, for the same network reason.

## Pictures

- `docs/main.webp`: pending
- `docs/after.webp`: pending

## Unsure

- That the live address serves this version of the code. It is taken from the old README.
