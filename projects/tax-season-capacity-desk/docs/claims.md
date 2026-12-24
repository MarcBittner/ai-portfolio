# Claims

- "It asks for 194 engineer-weeks against a capacity of 171.6, and lists who to hire." | src/taxdesk/headcount.py:29 | plan(14) gave 194 and 171.6
- "Code does the arithmetic." | src/taxdesk/capacity.py:13 | python -m taxdesk.evaluate passed with no gateway
- "The limit: the inputs are fixed invented data, and only growth changes the calculated tables." | src/taxdesk/data.py:5 | read api.py: only growth, vendor and incident are inputs, and the last two only pick which draft
- "A model reply is checked for citations and numbers." | src/taxdesk/llm.py:37 | live demo plan draft was rejected for a number not in the cited fact
- "The limit: the words are not checked, and a line break can hide a sentence with no citation." | src/taxdesk/llm.py:37 | live demo vendor draft was garbled and passed; "hire nobody [F3]" passed locally
- "Late means the fix no longer fits." | src/taxdesk/capacity.py:28 | live demo at 14 percent: slack -0.5 shows late
- "Overlapping incidents count once." | src/taxdesk/uptime.py:11 | evaluate invariant on overlapping windows
- "The limit: each impact share is typed into the data." | src/taxdesk/data.py:41 | read data.py
- "Hiring triggers follow set rules." | src/taxdesk/headcount.py:38 | plan() at 0, 4, 8, 14 and 30 percent
- "The limit: a manager is asked for even at zero growth." | src/taxdesk/headcount.py:46 | plan(0) listed an engineering manager
- "Months until six limits are reached, and which fixes are late" | src/taxdesk/data.py:8 | live demo table had six rows
- "Draft check: replies over 700 characters are dropped." | src/taxdesk/llm.py:40 | evaluate case too long

## Not run
- `uvicorn taxdesk.api:app --port 8080` was not started; the Try it steps were checked on the live demo.
- pytest ran on Python 3.13, not 3.11 (15 passed).
- No run against a model gateway from here; drafts were made by the live demo's gateway.

## Pictures
- pending (a script adds them later)

## Unsure
- none
