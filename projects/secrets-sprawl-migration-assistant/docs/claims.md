# Claims

- "The optional model words a diagnosis and suggests friction items." | src/sprawl/api.py:117 | read the use_llm branches
- "A suggested quote has to be a sentence from the named note." | src/sprawl/feedback.py:41 | read grounded()
- "It looks for letter patterns tied to the cause, so wrong advice can pass." | src/sprawl/diagnose.py:89 | read narrate()
- "The masked form still shows a few characters of most values." | src/sprawl/scan.py:50 | read mask(); page showed Zq…4
- "A check looks for raw values in it." | src/sprawl/validate.py:50 | read validate(); eval mutation blocked
- "The page still shows the draft." | src/sprawl/api.py:85 | read plan_ep(): draft is returned when blocked
- "It finds 7 secrets with the reasons for each score." | src/sprawl/scan.py:174 | live page
- "Scans up to 8,000 characters of your text" | src/sprawl/api.py:49 | read ScanReq max_length
- "models two dependencies, a password inside a connection string and the key the deploy pipeline uses." | src/sprawl/plan.py:30 | read rotation_order()
- "Checks: coverage, no raw values, ownership, rotation order, a rescan after patching, identity scope and recorded fetch success of at least 95 percent." | src/sprawl/validate.py:11 | live page listed seven checks

## Not run

The paste box was run with its sample text; all five Try it steps were run on the live address with Chromium. Tests (22 passed) and the eval ran here.

## Pictures

Pending.

## Unsure

Nothing.
