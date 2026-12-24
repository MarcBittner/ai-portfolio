# Claims

- "Code checks what the model proposes." | src/gapwatch/domain.py:181 | live Ask the model returned a plan with three checks
- "The model gives an action, a priority and a notice choice, and field rules test them." | src/gapwatch/domain.py:181 | read KEYS and validate(); live run showed them
- "The limit: the rules set floors, so a higher priority than needed passes." | src/gapwatch/domain.py:134 | judge() passed p1 with notice yes on a healthy quiet-road site
- "The server refuses to approve a blocked plan." | src/gapwatch/api.py:96 | live demo: Approve on the wait plan was refused
- "The limit: there is no sign-in, and approval only records the order in memory." | src/gapwatch/api.py:91 | approved on the live demo without credentials
- "A quiet road is told apart from a broken camera." | src/gapwatch/domain.py:69 | live I-80 case diagnosed road is quiet
- "With a working heartbeat and neighbouring traffic under 20% of normal, the road is judged quiet." | src/gapwatch/domain.py:72 | diagnose() at 20% did not give quiet road; live I-80 at 4% did
- "The limit: with the heartbeat lost, the diagnosis does not use traffic." | src/gapwatch/domain.py:70 | diagnose() with heartbeat lost and road 0% gave link or software hang
- "No reboot is accepted below 20% battery, or after two tries, or after one when the camera is online but reads nothing." | src/gapwatch/domain.py:87 | read reboot_allowed; python -m gapwatch.evaluate guard 7/7
- "It works with no model." | src/gapwatch/kit.py:85 | rule planner ran with no gateway
- "With no gateway set, a rule planner answers and says so." | src/gapwatch/kit.py:83 | pytest, 9 passed; note read in propose()
- "The page opens on **I-10 weigh station: battery nearly flat**, with a gap due in 20 minutes and only a remote reboot under way." | src/gapwatch/domain.py:48 | live demo board showed 20 min

## Not run
- `uvicorn gapwatch.api:app` was not started; the Try it steps were run on the live demo and the code was run through pytest and the evaluation.
- Python 3.13 was used, not 3.11.
- No local run against a real model gateway.

## Pictures
- pending (a script adds them later)

## Unsure
- none
