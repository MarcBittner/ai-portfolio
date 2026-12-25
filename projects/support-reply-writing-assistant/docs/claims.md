# Claims checked for the README

- "Under \"What a model is allowed to see\" the email address and card number are placeholders." | src/assist/redact.py:7 | pressed Check reply on the live demo.
- "Four of five edits in a hand-written model answer are blocked." | src/assist/api.py:111 | pressed Run the bad answer on the live demo: four blocked, one allowed.
- "Four invented tickets with a draft or an empty box" | src/assist/samples.py:3 | counted.
- "Patterns swap many email addresses, card numbers and US phone or social security numbers for placeholders." | src/assist/redact.py:7 | read the four patterns and pressed Check reply.
- "An edit must quote the reply exactly, and simple patterns block some new numbers, links and promises." | src/assist/model_edits.py:35 | read reject_reason(); the tests cover it.
- "Others pass, such as \"we will refund you\"." | src/assist/model_edits.py:17 | reject_reason() on an edit adding those words returned no objection.
- "A suggestion changes the text only after Accept or Tab." | src/assist/static/extension/assist.js:39 | read accept() and draw().
- "The assistant sends nothing to a customer." | src/assist/api.py:51 | read all routes: no send code.
- "A candidate passes if it saves at least as much typing as the baseline and is right 9 times in 10." | src/assist/evaluate.py:43 | ran python -m assist.evaluate: one change blocked, one ships.

## Not run

The extension was not loaded into a browser.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp later.

## Unsure

Nothing.
