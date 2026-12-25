# Claims

- "The model does not remove a flag the keyword rules found." | src/migration_planner/plan.py:50 | read notes.read and plan.assess; rule flags are recomputed and model flags only unioned
- "A model finding needs a known risk name and a quote from the note." | src/migration_planner/notes.py:88 | read parse_model; pytest
- "The quote needs six characters or more and must appear in the note." | src/migration_planner/notes.py:77 | read parse_model
- "A briefing is checked for new numbers." | src/migration_planner/brief.py:39 | pytest test_briefing_rejects_do_nothing; pressed step 3 live, source showed "model output rejected by validator"
- "Switching over is checked by code." | src/migration_planner/api.py:139 | live step 2 showed "Refused" with the reasons
- "Before a wave moves, three checks run: blockers resolved, earlier waves moved, and a restore rehearsal for waves holding databases or files." | src/migration_planner/plan.py:134 | live steps 2 and 3
- "With no gateway set the page still works." | src/migration_planner/notes.py:95 | pytest without LLM_GATEWAY_URL: 10 passed
- "Needs Python 3.11 or newer with the venv module." | pyproject.toml:11 | read
- "A note over 800 characters is refused." | src/migration_planner/api.py:48 | read

## Not run
- `./run.sh setup` and `./run.sh serve`: the Python on the writing machine has no venv pip support; the same install was done with uv, then `./run.sh test` (10 passed) and `./run.sh eval` (precision 1.0, recall 0.68) ran. Try it steps 1, 2, 3 and 5 were pressed on the live address; step 4 showed the pipeline file.

## Pictures
- pending

## Unsure
- none
