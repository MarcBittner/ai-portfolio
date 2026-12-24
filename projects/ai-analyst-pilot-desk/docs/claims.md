# Claims

- "The model picks, code writes the query." | src/pilot_desk/analyst.py:83 | tests passed; live page shows the plan and SQL
- "Filters come from your words." | src/pilot_desk/analyst.py:83 | read model_plan
- "Some questions are refused before the model." | src/pilot_desk/analyst.py:33 | live page: margin declined, model not called
- "Free-form SQL runs on a short leash." | src/pilot_desk/warehouse.py:60 | tests passed
- "A quote is cut from the notes." | src/pilot_desk/discovery.py:87 | read parse_model
- "**Data:** 3,000 orders and 120 customers generated from a fixed seed, so each start has the same rows." | src/pilot_desk/warehouse.py:20 | read _build
- "**State:** held in memory for up to 200 visitors and lost on restart." | src/pilot_desk/api.py:23 | read pilot()

## Not run

Commands are run in a copy of the folder. The "Run the same questions with the model" button was not pressed.

## Pictures

Pending; a script adds them.

## Unsure

None.
