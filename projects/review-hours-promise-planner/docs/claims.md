# What backs the README

Each line: the sentence, the code behind it, and what was run to test it.

- "That takes 11.1 h by Friday, and Ines has 7.5 h." | web/src/sample.test.ts:13 | `npm test` in web. By hand, in minutes: #418 is 420 lines at 200 an hour, 130. #425 is 80, and half again for the second look, 120. #424 is 130, #428 is 45, #431 is 90. With 150 for the flaky test that is 665, or 11.1 h. Five days of 90 minutes are 450, or 7.5 h
- "Four moves keep all five, each with its cost and what goes wrong without it." | web/src/sample.test.ts:15 | `npm test` in web, and steps 1 to 5 of Try it in a browser at 1360 and 390 px
- "The price is one day on Reroute when a driver drops out, and the panel says so." | web/src/sample.test.ts:42 | `npm test` in web, and step 5 in a browser
- "The plan uses no model." | web/src/advise.ts:80 | Stopped the container with the page open and searched again: the plan still came
- "No move skips a review." | web/src/model.ts:30 | Read the six kinds of move. `npm test` in web checks on 400 random plans that the author and people without approval are not given the review
- "A test repeats this on 40 random weeks." | web/src/advise.test.ts:49 | `npm test` in web
- "Code rejects a draft with a number that is not in the data, a listed word that judges, or no closing question." | src/promiseplanner/opener.py:60 | `pytest -q`. Tried digits, spelled numbers and "half". The word "one" is let through, and a true number used for the wrong thing is not caught
- "Without a model, or when a draft is rejected, a rule-based opener appears with the reason." | src/promiseplanner/opener.py:98 | `pytest -q` with no address, a dead address, a mistyped address and five broken replies
- "Only Draft an opener sends anything: one name and the counts." | web/src/OneOnOnes.tsx:16 | Searched web/src for `fetch`: this is the only call
- "The sample tries the full set of combinations of up to four moves." | web/src/advise.ts:99 | `npm test` in web checks that the search on the sample is not cut. Sets that contradict themselves are left out, such as stopping a change and sending it back
