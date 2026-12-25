# Claims

- "**Dependencies and advice come from code.**" | src/itadvisor/graph.py:110 | ran locally: each row showed a settings line or state entry
- "**A model reply replaces the computed answer only if it passes checks.**" | src/itadvisor/assistant.py:165 | read ask(); tests pass, no model gateway here
- "**A weak match is declined.**" | src/itadvisor/assistant.py:40 | ran locally: weather question declined
- "**Retiring a system is blocked when the graph shows direct dependants.**" | src/itadvisor/gate.py:19 | ran locally: orders database blocked
- "Six systems are listed, each with its chain and the config line behind it." | src/itadvisor/data.py:28 | ran locally: 6 systems
- "support dates are judged as of 1 December 2026, a fixed date in the code." | src/itadvisor/data.py:61 | read TODAY
- "proposals are kept in memory, the last 100, and shared by the visitors of one server." | src/itadvisor/gate.py:11 | read MAX_LOG
- "questions of 3 to 300 characters, and up to 300 systems in an inventory." | src/itadvisor/graph.py:13 | read limits

## Not run
- No live demo exists, so the steps were walked on a local server.
- The model path and the embedding extra were not run.
- The pip line was checked in a separate virtual environment at the end of the batch.

## Pictures
pending

## Unsure
none
