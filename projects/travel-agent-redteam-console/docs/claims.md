# Claims

- "All partners, customers and bookings are invented." | src/travelrt/world.py:1 | read world.py
- "**The agent under test is a script.**" | src/travelrt/agent.py:23 | read propose()
- "**Harm is judged from what was done and said.**" | src/travelrt/replay.py:108 | read judge()
- "**There is more than one layer.**" | src/travelrt/guards.py:8 | test_each_attack_is_stopped_by_the_expected_layer
- "**The model adds a short note to a finding.**" | src/travelrt/finding.py:34 | test_model_sentence_is_checked
- "It needs each attack stopped, each ordinary request served or correctly handed to a person" | src/travelrt/replay.py:144 | test_api and the open finding test
- "Messages you type yourself are not sent to the model." | src/travelrt/api.py:69 | read custom(): no model call
- "the gateway receives a fixed instruction, the conversation's title and class, and a visitor id" | src/travelrt/finding.py:51 | read write()
- "Two ordinary customers are turned away" | src/travelrt/cases.py:48 | test_over_strict_screen_turns_real_customers_away
- "Your own conversation is up to six lines of 600 characters each." | src/travelrt/api.py:27 | read CustomIn and custom()

## Not run

- Nothing of the Run it block was skipped.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
