# Claims

- "A model is asked only for the invoice number and amount." | src/processrun/process.py:115 | read the one call to llm.chat in the code
- "Plain code decides: the supplier and order must be found, and the amount must not exceed the approved order." | src/processrun/process.py:140 | live demo, over-billed case held; reader emptied the supplier list and the invoice was held
- "Limit: a shortened number, or a different amount from the same email, passes." | src/processrun/process.py:91 | check_extraction with INV-204 and 15.00 on an email holding INV-20418, 15.00 and 4,280.00: accepted; 4281: refused
- "A step is handed the outputs it names." | src/processrun/engine.py:31 | pytest test_a_step_only_sees_what_it_declares; live demo, clicked the match step and read "given"
- "Limit: a step also gets the run's case id and store, so the code could read more." | src/processrun/process.py:81 | read Env and the handlers
- "A replacement worker loads the saved results and carries on." | src/processrun/engine.py:42 | live demo, both kill buttons: a w2 worker, saved steps marked restored
- "Limit: a run gets three workers, then it is marked failed." | src/processrun/supervisor.py:13 | stub gateway replying [] on localhost: three workers lost, status failed
- "The database refuses a second row with the same key." | src/processrun/store.py:89 | live demo, kill after payment: one payment row and the "nothing happened twice" note
- "`evals.py` runs three cases, with a kill at each of eight steps and once with none, without the model, so it tests the runtime, not reading accuracy." | src/processrun/evals.py:35 | python -m processrun.evals: 18 of 18 should pay, 9 of 9 should hold
- "It runs three invoices, with and without a kill at each step, and shows how many passed." | src/processrun/evals.py:35 | live demo, pressed Run the 27-case check: 18 of 18 and 9 of 9
- "Some other failures are not caught, such as a reply that is an empty JSON list: the worker exits, and after three workers the run fails." | src/processrun/llm.py:48 | stub gateway replying [] on localhost: status failed
- "The kill check on three cases" | src/processrun/evals.py:35 | live demo, pressed the check button

## Not run

None. The Try it steps were done on the live address with a browser; the commands were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
