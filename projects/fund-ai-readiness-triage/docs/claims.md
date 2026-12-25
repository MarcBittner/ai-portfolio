# Claims

- "The model can tighten a reading, not loosen it." | src/readiness_desk/triage.py:72 | stub replies: a raise to mnpi/act was applied; test_model_can_raise_but_not_lower passed
- "A request the rules read as acting by itself cannot be approved." | src/readiness_desk/api.py:110 | approve U5 with a 20 character reason: 409
- "A tool passes a requirement on a sentence from its terms." | src/readiness_desk/vendors.py:73 | one-sentence terms: three rows silent; "We are on our way to single sign-on." gave sso met
- "The model's part of the note is checked." | src/readiness_desk/llm.py:91 | stub replies with a digit and with "will save": both rejected; the whole reply is measured; check_ask on a number in words returned no problem
- "The log keeps the last 50 entries, is shared by all visitors and clears on restart." | src/readiness_desk/api.py:15 | read: module level deque
- "Twelve questions in six areas give a stage and the missing controls" | src/readiness_desk/firms.py:3 | /api/firms and the page show 12 questions, six score bars

## Not run

- Live address: refused by this session's network. Steps 1 to 5 were run in a local browser with no model configured.
- A real model: none was available. Model behaviour was checked with stub replies.

## Pictures

Pending.

## Unsure
