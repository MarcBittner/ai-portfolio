# Claims in the README and what backs them

- "The department has 314 free hours and the request needs 86." | src/askdesk/advice.py:68 | By hand: focus hours to 5 Feb are 95+98+76+94+95+94+94+76+114 = 836, less 522 booked = 314. The work is 40+24+10 h, approval 6+4+2 h, together 86. The screen shows the same.
- "Two promised dates still break, because Identity has 27 free hours and needs 46." | src/askdesk/advice.py:51 | By hand: Nadia 95 and Tomas 98 focus hours, less 74 and 92 booked = 27. 40 h of work and 6 h of approval = 46. Browser run on the sample.
- "A partner takes work in a different project for $2,640, one commitment moves up, and every date holds." | src/askdesk/advice.py:166 | 16 h of Infrastructure work at $165 = $2,640. Browser run: no late row with the first trade.
- "Three dates break." | src/askdesk/advice.py:87 | Browser run after both absences: "3 promised dates do not hold."
- "Press **Go to the decision** and find trades again: coaching a second approver before the absence, plus a partner, brings all three back." | src/askdesk/advice.py:209 | Request run after both absences: the first trade is coaching plus a partner, with no date missed.
- "Each task takes the free hours of one qualified person, day by day, in priority order." | src/askdesk/engine.py:67 | tests/test_schedule.py: third piece of work, and nobody booked past their hours.
- "A second qualified person approves each task, and nobody approves their own." | src/askdesk/engine.py:145 | tests/test_schedule.py: author and approver differ in twelve tasks. Tried with one qualified person: blocked.
- "A partner cannot approve." | src/askdesk/engine.py:144 | tests/test_schedule.py: a partner with nobody qualified stays blocked.
- "If no single one keeps every date, it runs pairs." | src/askdesk/advice.py:229 | tests/test_advice.py: one move is enough. The sample: no single trade is enough and pairs are run. The largest plan ends its search at the limit.
- "The server refuses a plan that misses a fixed date until a name is given for who accepts it." | src/askdesk/decision.py:85 | tests/test_api.py: 409 without a name, 200 with one. Browser: the refusal shows where the button was pressed.
- "It refuses work with no ship date, and it does not pause a fixed commitment as a trade." | src/askdesk/decision.py:82 | tests/test_api.py: 409 for work with no ship date. Direct request to pause a fixed commitment: 422.
