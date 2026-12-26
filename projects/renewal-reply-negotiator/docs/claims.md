# Claims in the README and what backs them

- "A yes counts only when nothing is added to it." | src/negotiator/language.py:119 | `pytest -k plain_yes`: 17 emails. Tried to break it with "Best deal please", "accept our offer", "Is this a deal"; all three got through at first and are tests now
- "The rules allow 8% off for a year paid up front, and 26 seats, because 26 are in use." | src/negotiator/policy.py:66 | `pytest -k seats_stop`; by hand: the customer asks for 20 seats, 26 are in use, the higher number holds
- "The sample customer accepts $11,481.60 a year." | src/negotiator/policy.py:61 | `pytest -k refused_promise`; by hand: $480.00 x 0.92 = $441.60 a seat, x 26 seats = $11,481.60
- "The order was saved, so the renewal is closed with one order, not two." | src/negotiator/billing.py:20 | `pytest -k "lost_answer or parallel_writes"`: six writes at once leave one order
- "The floor holds for people too." | src/negotiator/policy.py:121 | `pytest -k floor`: a one-off price under the floor is refused with 422
- "It gets the next step of the rules, which is today's price." | src/negotiator/policy.py:103 | `pytest -k hidden_in_a_mail`: three replies in a row offer 0%, 8% and 15% off
- "A discount or seat count it reads has to be in the email." | src/negotiator/ai.py:66 | `pytest -k "rest_on_the_mail or another_role"`: a number from a price rise or a percentage is not taken as a wish
- "The seat price in the place of the yearly total is refused, even though both amounts are right." | src/negotiator/language.py:158 | `pytest -k swapped`: the email with both amounts swapped was sent before this check existed
- "It is rebuilt at each start, and when the sample data is over five days old." | src/negotiator/db.py:15 | restarted the container and read the first account again; `pytest -k five_days`: day 5 is kept, day 6 starts over
- "At Nordlicht Reisen the order really is lost, and the check says it is safe to write again." | src/negotiator/api.py:253 | `pytest -k lost_order`, and the same clicks in a browser: the second write leaves one order
