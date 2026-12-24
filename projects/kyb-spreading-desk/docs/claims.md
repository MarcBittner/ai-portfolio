# Claims behind the README

App runs used the "Run it" commands on Python 3.13 and Node 22, driven in a local Chromium. Model runs used a local stand-in gateway with fixed replies.

- "One printed total is off by 3,600." | src/kyb_desk/extract.py:141 | Opened the case: "printed 856,824, parts add to 860,424"
- "Code decides each case; the model drafts and suggests." | src/kyb_desk/workspace.py:131 | `run_case` calls no model. Ran the seeded cases with no gateway set: outcomes are the ones in the README
- "A memo with a number that is in no fact is rejected." | src/kyb_desk/memo.py:63 | Stand-in drafts "$9,999,999 [F3]" and "Coverage is healthy [F5]": rejected. Attempts to break it: "Net income was $1,204,331" and "Coverage is excellent" were accepted, which is the stated limit
- "The model may only pick an account from the right section." | src/kyb_desk/workspace.py:334 | Stand-in reply "revenue" for line 40: "not allowed in this section", rule suggestion shown. Reply "shareholder_loans" was offered, which is the stated limit. Sent "revenue" straight to the map route: accepted, which is the known gap
- "When screening is down, cases are held." | src/kyb_desk/workspace.py:199 | Engineering, screening made to time out, Re-run all cases now: hold 6, cleared 0
- "The table reader is tested against damaged files." | src/kyb_desk/evalset.py:89 | Run the eval: see the next line
- "In the built-in test it detected 30 of 30 planted faults and suggested the right value for 17 of 18 keying errors." | src/kyb_desk/evalset.py:89 | Run the eval: "Faults detected 30/30", "Keying errors fixed 17/18"
- "One of the 82 labels was accepted wrongly." | src/kyb_desk/evalset.py:40 | Run the eval: 82 labels tried, unsafe auto-accepts 1
- "A message is tried up to four times when the receiver fails, and the receiver refuses a changed body." | src/kyb_desk/workspace.py:324 | Receiver set to fail twice: two HTTP 503, then delivered. Send a tampered event: HTTP 400, signature does not match
- "Limit: it checks totals, so two errors that cancel out are not seen." | src/kyb_desk/extract.py:141 | Raised cash by 1,000 in a clean file and ran `tie_out`: one finding. Lowered receivables by 1,000 as well: no finding

## Not run

- The live address: this network refuses outside hosts. The Try it steps were done on a local run instead.
- A real language model: a stand-in gateway with fixed replies was used.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
