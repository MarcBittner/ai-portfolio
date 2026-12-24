# What backs the README

- "The draft raises dashboard containment from 50% to 58%, yet four rules block it." | tests/test_api.py:31 | `pytest`; by hand 19 of 38 is 50.0% and 22 of 38 is 57.9%; read on the page at 1360 and 390 px
- "The bot resolved only one more, and two more customers left without a solution." | tests/test_api.py:31 | `pytest`: resolved 17 to 18, false containment 2 to 4
- "That change made three conversations worse, one of them critical." | tests/test_api.py:32 | `pytest`, and undone in the browser
- "It promised a refund in 24 hours, and the policy says 5 working days." | src/botdesk/sample.py:68 | read in the sample; the rule blocks it in tests/test_api.py
- "A phrase that makes a conversation worse is refused, with the reason." | tests/test_input.py:64 | `pytest`, and a stub model that returned six phrases, four of them refused
- "It receives the topic name, its current phrases and the other topic names." | tests/test_input.py:104 | `pytest`, and the request body read at a stub model
- "A reply with an unbacked figure or deadline is blocked." | tests/test_gate.py:81 | `pytest`; tried "veinte horas", "media hora", "mañana mismo" and "5 días naturales", which passed before and are now blocked
- "The limit: a promise in other words, such as "we return the money", passes." | src/botdesk/gate.py:16 | "Te devolvemos todo el dinero" was tried and passes
- "It works without a model." | tests/test_input.py:93 | `pytest`, and the container with no address, a closed port, an unreachable address and a model that never answers
- "After 20 seconds without an answer the glossary takes over." | src/botdesk/ai.py:44 | a stub that waits 40 seconds: the answer came after 20.1 seconds
- "A customer who says the number is missing goes to a person at once." | tests/test_dialog.py:36 | `pytest`, and typed on the Probar screen
- "The server checks them again on publish and answers 409 if one fails." | tests/test_api.py:35 | `pytest`
- "Emails and ten-digit phone numbers are hidden in pasted conversations." | tests/test_input.py:23 | `pytest`
- "The server stores nothing." | src/botdesk/main.py:97 | no file or database write in `src`; two visitors at once (tests/test_api.py) and a container restart walked in the browser
- "120 conversations, 16 topics and 60 model calls per hour for all visitors." | src/botdesk/models.py:36 | the limit of 120 was hit in the browser; the hourly limit in tests/test_input.py
