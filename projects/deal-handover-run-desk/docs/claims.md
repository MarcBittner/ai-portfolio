# Claims in the README

- "The model does not write to systems." | src/handover/engine.py:115 | read: `payloads` takes settled facts, the model is called in facts.py only
- "The page compares this with a script that just sends again: 2 projects." | src/handover/engine.py:308 | tests/test_engine.py: the plain count is the records that exist plus the one sent again
- "Before papers go to a model, email addresses and most phone numbers are hidden, and the page shows the text that was sent." | src/handover/facts.py:118 | tests/test_facts.py looks for both in the prompt
- "The sample opens with built-in word rules, so that it looks the same each time." | src/handover/main.py:67 | tests/test_api.py starts the sample with a model address set
- "Changing an answer ends it." | src/handover/engine.py:251 | tests/test_engine.py changes and takes back answers after the approval
