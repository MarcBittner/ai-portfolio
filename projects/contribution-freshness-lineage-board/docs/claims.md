# Claims checked

- "A named cause is checked." | src/contribboard/agent.py:73 | pytest: wrong model cause rejected; live triage accepted with a confused explanation
- "The model only picks a query." | src/contribboard/agent.py:97 | stubbed model; an invented tool refused (pytest); ai_agent rows showed ssn withheld
- "Repeats are dropped by event id." | src/contribboard/pipeline.py:76 | live step 3: 80 repeats ignored, $0 drift
- "With safeguards on, the loader adds tasks as work piles up." | src/contribboard/pipeline.py:93 | surge off: 31 min behind; on: 0 min, max tasks 3
- "A new unclassified column is held." | src/contribboard/lineage.py:35 | live step 5: readable by three roles without safeguards, held with them
- "The model sees three measurements, and its cause is accepted only if code reaches the same one." | src/contribboard/agent.py:57 | read evidence string; stubbed wrong cause rejected

## Not run

- The git clone line. The other commands ran on a copy with Python 3.13; uvicorn was not left running.

## Pictures

- Pending. docs/main.webp and docs/after.webp come from a script.

## Unsure

- Nothing kept that is unsure.
