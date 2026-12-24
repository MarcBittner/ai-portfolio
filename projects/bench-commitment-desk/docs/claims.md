# Claims and what backs them

Each line quotes a sentence of the README, names the code behind it, and says what was run.

- "Read the first ask. Sales wants a proof for Quillmoor Mutual by 22 January, with Odalys." | src/benchdesk/sample.py:62 | `pytest tests/test_api.py -k guided_path`, and read on the screen
- "Under As asked it is on time, but two carriers lose their renewal dates and the delays cost other work $140,000." | tests/test_api.py:23 | `pytest -k guided_path`. By hand: Odalys gives 30, 14 and 8 h to the proof in weeks 1 to 3. The 80 h of rating tables then end in week 5 and the 24 h parallel run in week 6, on 12 February. It had to be ready by 1 February, so one month is lost: $60,000. The other carrier is ready on 9 April and not by 3 April: $80,000
- "Commit this plan stays locked until both carriers are ticked as agreed." | web/src/AskPanel.tsx:55 | Chromium: one tick leaves the button locked, two open it. The server refuses as well: `pytest -k needs_each_customers_agreement`
- "No promise breaks, and an internal tool slips one week for $3,000." | tests/test_api.py:23 | `pytest -k guided_path`. By hand: Marek gives 44 h to the proof, then 12, 30, 30, 30 and 8 h to the 110 h tool. That ends in week 6, on 12 February, and the target was 5 February
- "It says how many hours must leave the scope." | src/benchdesk/search.py:367 | Chromium: after step 2 it says 60 h less, 120 h down to 60 h
- "It takes three of the four asks and says why the last stays out." | tests/test_api.py:45 | `pytest -k best_set_leaves_out`, and in a container with half a processor
- "Every promised date and internal target, with the reason for each miss" | web/src/view.ts:37 | One line for each engagement. Tried with leave, with nobody able to do the work, and with hours set to 0
- "Who works on what for 13 weeks, with leave and hours lost to switching" | src/benchdesk/schedule.py:8 | `pytest tests/test_schedule.py`
- "Turns the text of a request into sized packages and a list of open questions" | src/benchdesk/intake.py:157 | `pytest tests/test_intake.py`, and tried with empty, very long and unrelated text
- "Code sets the hours and works out the answer." | src/benchdesk/intake.py:91 | `pytest -k hours_come_from_code`: a model that says 2 h still gets 90 h
- "Dates and customers must be in the text." | src/benchdesk/intake.py:138 | `pytest -k does_not_support`, and a test model that invents a date: the screen says it was ignored
- "If none is connected or it fails, word rules read the request." | src/benchdesk/intake.py:169 | `pytest -k falls_back`, and a container that points at a dead address
- "It stops at 9,000 plans, so on a large bench the answer may not be the best one." | src/benchdesk/search.py:10 | `pytest -k brute_force`
- "Taking asks together can take ten seconds, and stops at 45." | src/benchdesk/search.py:12 | Timed on 24 December 2026 in a container with half a processor: about 7 seconds for the sample. The 45 seconds are the limit in the code
- "schedule cases worked out by hand, and a search compared with brute force on small benches." | tests/test_search.py:121 | `pytest -k brute_force`: 60 random benches. The hand working stands beside each case in `tests/test_schedule.py`
