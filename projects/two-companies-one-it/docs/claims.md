# Where each claim in the README comes from

- "The first screen says "Harbor on-site directory would renew for $46,800"." | tests/test_advice.py:68 | the sample checked for 21 different weeks; by hand: 46,800 a year, a 12-month term
- "14 sites would be without desk phones for 5 days, and 12 sites without the directory for 6." | tests/test_advice.py:78 | the same test, and the clicks done in a browser on the running container
- "One week of outside help costs $3,800 and saves both." | tests/test_advice.py:81 | by hand: 40 h x $95 = $3,800; the plan afterwards has 0 site-days
- "It is refused: two people at one clinic still sign in before 8 a.m., and 412 patient records are missing from the archive." | tests/test_advice.py:148 | by hand: 18,260 - 17,848 = 412; the button pressed in a browser
- "Every retirement on a timeline, with notice dates, contract ends and lost weeks" | web/src/Order.tsx:65 | one bar per tool in the order of work; a tool that is already off has no bar and is no longer a retirement to do
- "With no address, or a call that fails or takes over 20 seconds, rules write the memo and the page says so." | src/oneit/memo.py:92 | address unset, a refused address, and one that hangs: answered by rules after 20.0 s
- "To switch a tool off, the sign-in export has to cover it, be at most 7 days old and show nobody for 14 days." | tests/test_advice.py:205 | refused with no export, an 8 day old one and a sign-in 3 days ago; allowed after a last sign-in 26 days ago
- "A letter is safe with 7 days to spare, a number you can change." | src/oneit/model.py:89 | tests/test_plan.py, five days to spare against a rule of five and of six
- "Then the lower three-year cost wins, or within 10% the one that moves fewer people." | src/oneit/survivors.py:7 | the four survivor cases in tests/test_advice.py, totals worked out by hand
- "60 tools, 20 retirements at once, 20,000 sign-ins and 2 MB per request." | src/oneit/usage.py:12 | 60 in src/oneit/model.py, 20 in src/oneit/plan.py, 2 MB in src/oneit/main.py; 2.1 MB answered with 413
- "small random plans against every possible order" | tests/test_plan.py:177 | 40 plans of five tools in the suite; 150 more of six tools during review, no difference
