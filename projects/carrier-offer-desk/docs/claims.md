# Where the README's claims are checked

- "Of the three parts, only one has proved its place." | src/offerdesk/replay.py:44 | Replay with the default settings: one part reads Keep it, two read No proof
- "The tests compare it with a search of all schedules on 40 small cases." | tests/test_plan.py:53 | pytest tests/test_plan.py
- "The offer climbs to $2,575, then $2,650." | tests/test_desk.py:112 | Browser walk of Try it, and the sample path test
- "The chance of an ordinary day falls to 35%, and the button now says Approve and send offer." | src/offerdesk/desk.py:21 | Browser walk of Try it
- "The size of an ordinary day, 4%, and of a broken one, 20%, are set by hand." | src/offerdesk/learn.py:15 | Read in the code
