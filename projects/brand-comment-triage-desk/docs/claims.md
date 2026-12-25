# Claims

- "Code decides what kind of comment it is." | src/commenttriage/domain.py:138 | Live: proposals carry the detected class; test_first_scenario_is_flagged_and_risky_change_is_blocked.
- "Text patterns set the class, and a proposal with another class is blocked." | src/commenttriage/domain.py:138 | Live "Try a risky change by hand": blocked.
- "The limit: the patterns are a short word list." | src/commenttriage/domain.py:28 | detect("It gave me hives") returned unknown.
- "The limit: the patterns are a short word list." | src/commenttriage/domain.py:29 | detect("you are trash") returned safety-issue.
- "A complaint cannot be hidden when it is read as a complaint." | src/commenttriage/domain.py:17 | Read ALLOWED and validate().
- "The limit: an angry one that calls people idiots is read as abuse, and one with an http link as spam, and both may be hidden." | src/commenttriage/domain.py:28 | detect() returned abusive for an insult plus order text, spam for text with a link.
- "A recognised safety report goes to the crisis team." | src/commenttriage/domain.py:17 | Live allergy case: right action escalate-crisis.
- "No other action passes, and a public reply fails a check." | src/commenttriage/domain.py:142 | Live "Ask the model": a signed reply on the crisis case was blocked.
- "Replies are checked for forbidden content." | src/commenttriage/domain.py:151 | evaluate: guard 8/8.
- "The limit: they match phrases and separate digit runs." | src/commenttriage/domain.py:37 | judge() on a reply "Lumen Bikes says it costs five hundred, money back!" returned passed.
- ""bit.ly/go" passes the link check, and "money back" passes the promise check." | src/commenttriage/domain.py:37 | judge() replies; LINKISH and PROMISE have no match for them.
- "A blocked proposal cannot be approved." | src/commenttriage/api.py:91 | pytest test_blocked_change_cannot_be_approved_and_passing_one_can.

## Not run

- uvicorn command: the app was driven by its tests, functions and the live page.

## Pictures

- Pending.

## Unsure

- Nothing.
