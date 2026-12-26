# Where the README's claims are checked

- "Of the three parts, only one has proved its place." | src/offerdesk/replay.py:73 | Replay with the default settings: one part reads Keep it, two read No proof
- "The tests compare the run with a search of all schedules on 40 small cases." | tests/test_plan.py:49 | pytest tests/test_plan.py
- "The offer climbs to $2,575, then $2,650." | tests/test_desk.py:103 | Browser walk of Try it, and the sample path test
- "The chance of an ordinary day falls to 35%, and the button now says Approve and send offer." | src/offerdesk/desk.py:15 | Browser walk of Try it
- "The size of an ordinary day, 4%, and of a broken one, 20%, are set by hand." | src/offerdesk/learn.py:13 | Read in the code
- "That breaks an assumption of the desk, and the whole desk now reads "Drop it"." | src/offerdesk/replay.py:73 | Browser walk of Try it with 8 broken days in 100 and 50% room: -$25 a load, plus or minus $24
- "The ordinary-day check now reads "Keep it"." | src/offerdesk/replay.py:73 | Browser walk of Try it with 30 broken days in 100: $18 a load, plus or minus $8
- "The carrier wants $2,750." | src/offerdesk/sample.py:68 | Browser walk of Try it
- "The second carrier says yes at once, but its authority is 11 days old, so it cannot be booked." | src/offerdesk/desk.py:13 | pytest tests/test_desk.py, and tried in the browser: no Book button appears
- "The limit: this check costs a few dollars a load on calm days." | src/offerdesk/replay.py:173 | Replay with the default settings: -$5 a load on an ordinary day
