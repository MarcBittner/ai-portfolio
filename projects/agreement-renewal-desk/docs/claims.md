# Claims, for the reviewer

Everything was run on a local copy with Python 3.11, because this session's network blocks the live address. "Browser" means Chromium against that local copy.

- "The next step comes from five fixed rules." | src/renewaldesk/rules.py:27 | The six sample accounts show all five steps. Read through the five returns in `play`.
- "Limit: an account shows one step even when two apply." | src/renewaldesk/rules.py:36 | The account with three end dates shows "Move to one agreement" while it renews in 53 days with 76% in use.
- "The account with three end dates also renews in 53 days, and its tag does not say so." | src/renewaldesk/rules.py:23 | Browser: 53 days in the Renews in column, from 2027-01-04 to 2027-02-26.
- "Idle licences count by what they cost." | src/renewaldesk/rules.py:14 | First account: 43% weighted, against 39% if licences were simply added up (1630 of 4200). test_adoption_is_weighted_by_value passes.
- "Limit: a licence is either in use or not." | src/renewaldesk/data.py:8 | Read: the data holds bought and used counts and no measure of activity.
- "The forecast keeps likely money apart from committed money." | src/renewaldesk/rules.py:59 | Browser: $327,100 weighted with $143,000 committed under it. Setting Propose moved the first and not the second.
- "Limit: the percentages are assumptions, and the price of a new agreement does not change the forecast." | src/renewaldesk/app.py:49 | Read: the forecast takes today's yearly value. With Term at 5 years, moving the stage to Propose raised the forecast by 40% of the old $302,000, not of the new price.
- "The meeting brief is filled in from the account." | src/renewaldesk/rules.py:66 | Compared the brief of the three-suite account with its table: $302,000, 76%, 490 idle, February 26.
- "It asks for someone to own a rollout even when 95% is already in use." | src/renewaldesk/rules.py:78 | Read the brief of the account at 95%: it still asks to name an owner for the rollout.
- "One agreement comes to $292,336 a year, or $1,461,680 in total." | src/renewaldesk/rules.py:52 | Browser with Term 5 years and growth 10: 302,000 x 1.10 x 0.88 = 292,336, times 5 = 1,461,680.
- "Today's contracts cost $302,000 a year." | src/renewaldesk/data.py:14 | Browser, and 132,000 + 96,000 + 74,000.
- "The first account is tagged Rescue renewal, and At risk from low adoption shows $382,000." | src/renewaldesk/app.py:56 | Browser after a reset. 214,000 + 168,000.
- "Each deal counts for 20, 40, 60 or 90 percent of its yearly value, depending on the stage." | src/renewaldesk/rules.py:5 | STAGES holds 0.2, 0.4, 0.6 and 0.9. Moving $302,000 from the first to the third stage added $120,800.
- "Use is low under 60% and high from 85%." | src/renewaldesk/rules.py:9 | LOW_ADOPTION is 0.6 and HIGH_ADOPTION 0.85. The first account changes tag when it goes from 56.6% to 65%.
- "Weighted forecast rises from $327,100 to $447,900 and the gap shrinks." | src/renewaldesk/rules.py:60 | Browser: gap from $572,900 to $452,100.

## Not run

- The Try it steps on the live address: this session's network refuses it. The same steps were done in a browser on the local copy, and the results in the README come from there.

## Pictures

- `docs/main.webp`: pending. Screen to take: after Reset sample data, no account selected.
- `docs/after.webp`: pending. Screen to take: the account with three suites, Term 5 years, down to the meeting brief.

## Unsure

- None.
