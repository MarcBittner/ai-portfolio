# Claims

- "Launch is forecast for week 18 against a committed week 14, and three blockers wait for a decision." | src/dtv/engine.py:71 | opened the live app; the cards read Week 18, committed week 14, three blockers undecided
- "Launch returns to week 14, but first-year consumption is $238,000." | src/dtv/engine.py:45 | pressed the three options in the live app; cards read Week 14 and $238,000
- "Launch moves to week 15 and consumption rises to $302,000, so here one week late is worth more than cut scope." | src/dtv/engine.py:45 | pressed the two other options in the live app; Week 15 and $302,000
- "The dates are computed, not written by a model." | src/dtv/engine.py:5 | engine.view with several choice sets; no model call in engine.py
- "Each milestone starts when the ones it waits on end, and launch is the end of the last one." | src/dtv/engine.py:12 | read schedule(); ran it
- "A delay on a side branch moves the launch only once it outgrows the spare time there." | src/dtv/engine.py:12 | chose only the team lead option: launch stayed at week 18
- "The go answer is a rule." | src/dtv/engine.py:96 | engine.view with all choices and gates gave go; a late plan with all gates did not
- "It needs the committed week, a decision on each blocker and every gate met." | src/dtv/engine.py:87 | same runs
- "The adoption gate is read from the pilot numbers." | src/dtv/engine.py:62 | sent "adoption" in met without pilot week 4: no go
- "The other open gates are met by pressing a button, with no evidence attached." | src/dtv/engine.py:66 | pressed Record as met in the live app
- "Keeping the date can cost scope, and the screen says so." | src/dtv/program.py:37 | read the options; the live cards showed 76% after the three fast choices
- "Two of the date-saving options lower the share of work the tool can reach, to 85% and 90%." | src/dtv/program.py:46 | engine.view for each option
- "The third takes lead hours, which the money forecast does not count." | src/dtv/program.py:55 | its cap is 1.0; chose it alone, consumption did not change
- "Some malformed replies, such as an empty list of choices, make the draft fail, and the page asks you to try again." | src/dtv/review.py:60 | fake reply {"choices":[]} raised IndexError in draft()

## Not run

- A real model endpoint was not set up locally. The live demo drafted a review; its draft was rejected and the plain summary shown.

## Pictures

pending

## Unsure

none
