# Claims in the README

- "The model reads, code decides." | src/notepin/solver.py:239 | tests/test_model.py: facts from a stubbed model go through `decide`; no reply names the pin
- "A fact needs the crew's own words." | src/notepin/model.py:120 | tests/test_model.py: nine unbacked facts, each dropped with its reason
- "Two readers are compared." | src/notepin/model.py:181 | tests/test_model.py: a bank read two ways is left out and the crew is asked
- "A close second stops the pin." | src/notepin/solver.py:294 | tests/test_solver.py: with a 50 m gap C-4, out by 45 m, turns a pin into a question
- "It works without a model." | src/notepin/model.py:212 | server run with the address unset and with a dead address, then `/api/read`
- ""Let the words overrule the phone" saves 8 questions and is held for 2 wrong pins." | src/notepin/trial.py:14 | walked in a browser after adding the first note: 20 questions against 12, wrong pins on notes 37 and 38
- "Its words fit C-13, but the phone was on the other bank, 7 m from C-23." | src/notepin/data/sample_notes.json:3 | tests/test_api.py and the first screen
- "are not used as facts, and the panel says so." | src/notepin/words.py:34 | tests/test_reader.py: nine notes that leave a bank, way or distance open; the first one opened in a browser
