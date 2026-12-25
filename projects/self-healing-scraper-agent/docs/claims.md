# Claims checked for this README

- "A model proposal must pass the checks." | src/scraper_agent/agent.py:58 | pytest: a wrong selector and an offline reply are not used
- "Silent changes are looked for." | src/scraper_agent/extract.py:79 | live demo: the format change was caught and repaired
- "Format faults get a narrow repair." | src/scraper_agent/agent.py:179 | live demo scenario 2
- "A failed repair is not saved." | src/scraper_agent/agent.py:204 | read agent: the failed path returns before the save step
- "the row count stays within 25 percent of the last good run." | src/scraper_agent/extract.py:90 | read validate
- "After a gateway HTTP error, connection failure or offline reply it is skipped for 120 seconds, unless memory is reset." | src/scraper_agent/agent.py:19 | read propose
- "Three pages in four layouts, checked without a model" | src/scraper_agent/eval.py:18 | python -m scraper_agent.eval; live demo Eval tab

## Not run

- Docker image: not built on purpose.

## Pictures

Pending, added by script.

## Unsure

None.
