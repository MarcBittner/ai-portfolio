# Claims and where they are checked

- "Load to add, which row, and whether to survive a lost cooling unit" | src/podcap/app.py:15 | used the three inputs on the live page
- "Temperature limits use the pessimistic estimate." | src/podcap/agent.py:24 | read violations(): model.upper = estimate + 2 sd
- "A rack without a sensor gets a wider band." | src/podcap/model.py:58 | pytest test_racks_without_sensors_are_less_certain
- "A surprising reading stops the run." | src/podcap/agent.py:17 | live "CRAH 2 fan degrades" and the blanking panel: rolled back
- "The policy learns on the model." | src/podcap/rl.py:90 | read train(): tables(model); rollout uses the facility tables
- "With one cooling unit lost the inlet limit checked is 32 °C." | src/podcap/plant.py:17 | read RIDE_THROUGH_LIMIT
- "questions are not stored" | src/podcap/app.py:66 | read the routes; the only caches are the fitted model and training results

## Run
pytest -q 12 passed, ruff passed. Try it steps walked on the live address with Chromium.

## Not run
- `pip install -e ".[dev]"` was run as `uv pip install -e '.[dev]'` in a fresh virtual environment.
- `python -m podcap` was started locally on port 8099 and answered /health; the Try it steps were walked on the live address.

## Pictures
pending

## Unsure
none
