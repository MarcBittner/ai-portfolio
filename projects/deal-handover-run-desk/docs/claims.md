# Claims in the README

- "The model does not write to systems." | src/handover/engine.py:98 | read: `payloads` takes settled facts, the model is called in facts.py only
- "The page compares this with a script that just sends again: 2 projects." | src/handover/engine.py:278 | tests/test_engine.py: the plain count is the records that exist plus the one sent again
- "Before papers go to a model, email addresses and most phone numbers are hidden, and the page shows the text that was sent." | src/handover/facts.py:113 | tests/test_facts.py looks for both in the prompt
