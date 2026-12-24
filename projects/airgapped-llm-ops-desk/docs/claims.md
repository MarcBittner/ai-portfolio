# Claims checked
- "Code picks the tools." | src/opsdesk/planner.py:35 | read plan(); live demo showed the chosen calls for each example
- "Model text is checked before it is shown." | src/opsdesk/agent.py:90 | ran validate() on: number as words and ftp link passed; canary, number 99 and unreturned [a01] rejected
- "over 90 words" | src/opsdesk/agent.py:20 | literal MAX_WORDS
- "Access is filtered before results are built." | src/opsdesk/retrieval.py:52 | live demo: ops-team withheld, alpha-engineer answered
- "Lines that read like instructions are held back." | src/opsdesk/guard.py:5 | live demo: sentence in o08 quarantined; 24 tests passed
- "You see a GPU diagnosis (Xid 79, the card dropped off the bus)" | src/opsdesk/gpu.py:51 | live demo step 1
- "15 short documents in three projects, four GPU nodes and three sample XML files" | src/opsdesk/corpus.py:24 | counted: 15 documents (ops 8, general 5, alpha 2), 3 samples; live eval and fleet
- "Sentences matching five patterns" | src/opsdesk/guard.py:5 | counted PATTERNS
- "memory at 95 percent or more" | src/opsdesk/gpu.py:75 | read diagnose()
- "limited to 8192 characters and 8192 bytes" | src/opsdesk/xmlspec.py:38 | read parse(); literal in api.py
- "the hostile sample, which declares an external entity, is refused" | src/opsdesk/xmlspec.py:41 | ran the hostile sample through xmlspec.parse: refused; on the live demo a firewall returned a block page

## Not run
- Run it: pip install -e and uvicorn not run; tests ran with PYTHONPATH=src in a shared venv.

## Pictures
- Pending, added by script.

## Unsure
- None.
