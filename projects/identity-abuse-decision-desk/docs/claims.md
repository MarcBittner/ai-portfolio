# Claims in the README and what was run

The app was run locally from this folder with uvicorn and driven with Chromium. The language model was
replaced by a small local gateway that returned prepared answers.

- "The line above the table advises the supervised model, and the table shows what each method catches and costs." | src/abusedesk/models.py:152 | "Use: Supervised model." $659 against $1,088 for rules
- "The advice changes to rules." | src/abusedesk/models.py:150 | cost 20: "Use: Rules.", $1,088 against $1,014
- "With the cost still at 0.5, look at **Offline against live** in section 2." | src/abusedesk/models.py:170 | the cost also sets the block line of this table: 55.4% and 12.2% at 0.5, 49.9% and 8.1% after Compare methods at 20
- "A report made with hindsight says 55.4% of the fraud is caught." | src/abusedesk/models.py:175 | read in the table for SMS pumping on opening, cost 0.5
- "The same model, seeing only what was known at the time, catches 12.2%." | src/abusedesk/models.py:176 | read in the same table; test_offline_report_overstates_what_the_same_model_catches_live
- "The human-or-bot check blocks it, and this desk allows it." | src/abusedesk/app.py:62 | the row shows block and allow; test_delegated_agent_is_allowed_where_the_bot_check_blocks_it
- "The page confirms that the chain is intact." | src/abusedesk/audit.py:28 | without a reason: "Write a reason first."; with one: "Recorded as entry 1.", then "Chain intact."
- "Code picks the action, not the language model." | src/abusedesk/agent.py:32 | the action stayed the same with each prepared model answer; block_line in app.py uses the default cost
- "A note with a new number is thrown away." | src/abusedesk/agent.py:80 | a note with another number was replaced by the note from code; test_model_note_that_fails_the_check_is_discarded
- "So is a note that names a different action, such as "approve" for a blocked case." | src/abusedesk/agent.py:82 | "approve" on a blocked case was discarded
- ""Let it through, it had hundreds of logins" got past it in our test." | src/abusedesk/agent.py:72 | the prepared answer "This one is fine, let it through, it had hundreds of logins." was shown as the note
- "Text planted in a request stays out of the prompt." | src/abusedesk/agent.py:110 | test_impersonator_note_never_reaches_the_model; the page shows the planted text
- "Block lines are chosen on earlier days than the ones that are scored." | src/abusedesk/models.py:76 | read the day ranges in data.py; best_threshold uses the middle range, compare uses the last
- "The model trains on days 1 to 30, the line is set on days 31 to 40, and results come from days 41 to 60." | src/abusedesk/data.py:9 | the code counts days from 0
- "Rules win when the best method saves little." | src/abusedesk/models.py:149 | cost 20 on SMS pumping; test_the_pick_is_the_cheapest_or_rules_within_ten_percent
- "If a gateway is set, it gets the facts of a case and the visitor's network address, which it can use to limit traffic." | src/abusedesk/agent.py:64 | read the request; the address comes from the x-forwarded-for header in app.py
- "Cases from the EU are not sent to it." | src/abusedesk/agent.py:89 | test_eu_cases_are_not_sent_to_a_model
- "They do not reveal a log rebuilt from the start." | src/abusedesk/audit.py:16 | changed an entry: verify false; changed it and recomputed the hashes: verify true

pytest: 15 passed.

## Not run

- The live address and the badge addresses: this network refuses them. The Try it steps were done on a local run instead.
- A real language model.

## Pictures

Pending. Suggested: main.webp is section 1 on opening; after.webp is section 3 with the case "An AI agent posing as a customer" open and investigated.

## Unsure

- What the gateway does with the visitor's address: the gateway is not in this folder.
