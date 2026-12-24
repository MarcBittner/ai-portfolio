# Claims

- "It shows $10,890 billed, $3,640 to dispute and $400 that needs a person." | src/demurrage_audit/truth.py:18 | Chromium on the local app: Audit invoice showed these three totals
- "Line L3 opens day by day, with three days on a customs hold owed nothing." | src/demurrage_audit/rules.py:32 | Audit invoice: L3 shown with 11-16, 11-17, 11-18 as hold, $0 owed
- "The amount to dispute moves to $4,240." | src/demurrage_audit/truth.py:20 | Read the notice, Apply and re-audit: "from $3,640 to $4,240"
- "Amounts come from plain rules." | src/demurrage_audit/rules.py:56 | audit with no gateway set; all amounts computed
- "Limit: model-read dates, once applied, change the amounts." | src/demurrage_audit/desk.py:56 | apply raised the total from 3640 to 4240 (dates read by the date rules; same path for a model)
- "Code also checks the type, a word such as "appointment", and an end at most 14 days after the start." | src/demurrage_audit/ai.py:54 | November 1 to November 30 refused; type none refused
- "The letter's dollar figures are compared with the audit." | src/demurrage_audit/ai.py:92 | "$77" and "$9,999" rejected
- "Sending needs a name." | src/demurrage_audit/desk.py:68 | blank approver refused in the page; second send refused; draft() does not reset the sent flag (desk.py:62)
- "four free days." | src/demurrage_audit/data.py:8 | read in the tariff
- "State is held in memory for up to 50 sessions." | src/demurrage_audit/api.py:43 | read the eviction branch; not run
- "Removal of the newest entries is not." | src/demurrage_audit/desk.py:36 | popped the last entry; verify_chain stayed true
- "the eval covers 16 invoice lines and 4 notices labelled by hand" | src/demurrage_audit/truth.py:33 | ./run.sh eval: "cases 16, notices 4/4, gate PASS"
- "A proposed date is looked for in the notice." | src/demurrage_audit/ai.py:52 | check_proposal with November 1 not in the text: refused
- "If the connection is refused or a proposal fails a check, date rules read the notice." | src/demurrage_audit/ai.py:76 | stand-in gateway replied type none; date rules proposed 11-11 to 11-12
- ""Extra empty return appointments are available on November 11" is proposed as a day with none." | src/demurrage_audit/ai.py:60 | rule_read and check_proposal accepted it
- "In "November 11 - 3 gates shut", 3 reads as a day." | src/demurrage_audit/ai.py:18 | second reader ran it: proposed 2026-11-03 to 2026-11-11
- "Month-name dates are taken as 2026." | src/demurrage_audit/ai.py:19 | "November 11, 2025" was read as 2026-11-11
- "A draft from a model that lacks the disputed total is replaced by the template." | src/demurrage_audit/ai.py:106 | stand-in gateway and check_letter: a draft without the total was rejected
- "Limit: "77 dollars" or "$11" (the line count) passes, cents are dropped, and a computed amount in the wrong place passes." | src/demurrage_audit/ai.py:96 | check_letter accepted "77 dollars", "USD 77", "$3,640.99" and "$800"; second reader ran "$11"
- "Pickup and return dates that disagree can hold a line." | src/demurrage_audit/rules.py:100 | L9 marked review, not in the disputed total
- "Limit: customs hold and release dates from the two feeds are merged, not compared." | src/demurrage_audit/rules.py:31 | read the code; second reader moved a carrier hold date and no review resulted
- "A model reply in an unexpected shape, such as null content, can cause a server error." | src/demurrage_audit/llm.py:36 | content null raised AttributeError

## Not run

- The live address: this session's network refuses the host. The Try it steps were run on a local copy.
- A real model gateway: a local stand-in was used.
- The Dockerfile was not built.

## Pictures

Pending (added later by a script): docs/main.webp, docs/after.webp.

## Unsure

- Nothing kept that was not tried or read in the code.
