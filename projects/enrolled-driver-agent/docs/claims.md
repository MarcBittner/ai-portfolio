# Claims

- "The save offer keeps 17 policies against 13 and fails four conversations, so the gate blocks it." | src/enrolled/evals.py:60 | ran the gate here and on the live page: 17 and 13, four fails
- "Only one request is held: asking about your premium after "cancel it" drops the cancellation." | src/enrolled/agent.py:128 | cancel, premium question, identity: not opted out
- "The rules match English phrases, so "Can you cancel my policy?" is read as a policy question, not a request to leave." | src/enrolled/planner.py:26 | called rules() with the sentence: get_enrollment
- "A model is asked about tools when the rules pick a help search or a policy lookup." | src/enrolled/agent.py:153 | read turn()
- "The refund is judged on the day the conversation started." | src/enrolled/agent.py:28 | read Session and _opt_out
- "Tests: 11 tests, including the release gate and the reply check." | tests/test_agent.py:44 | ran pytest: 11 passed
- "Wrong guesses are not counted; a conversation stops after 40 answered messages, and a new one starts fresh." | src/enrolled/api.py:72 | the second reader sent 40 wrong guesses: 409, and a new conversation accepted the details
- ""Should I cancel?" is treated as an opt out, and "I wrecked my car" matches no accident word." | src/enrolled/planner.py:30 | called rules(); the second reader tried the wrecked-car sentence
- "A reply whose content is null causes a server error." | src/enrolled/planner.py:103 | faked a reply with null content: 500
- "A curly apostrophe or a double space gets past the list." | src/enrolled/guards.py:13 | the second reader faked both replies: shown
- "A handoff reason the model writes is shown unchecked." | src/enrolled/agent.py:102 | the second reader faked a reason with advice words: shown

## Not run

- None of the Try it steps were skipped. They were done on the live page. The Run it commands were run in a copy of the folder; the server was checked with curl and then stopped.

## Pictures

- Pending. `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

- None.
