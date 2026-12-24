# Claims checked
- "The queue carries only a storage key." | src/allergy_pipeline/handlers.py:27 | read ingest(): queue body is the key; 21 tests passed
- "A filed message is not filed twice." | src/allergy_pipeline/handlers.py:61 | local run: LAB-1001 resend marked duplicate
- "A birth date mismatch is held." | src/allergy_pipeline/handlers.py:51 | local run: LAB-1004 stayed dead-letter after confirming f256
- "Answers come from the record." | src/allergy_pipeline/chart.py:99 | local run: peanut quoted, penicillin had no answer
- "Six new messages arrive under two older ones: three are stored, one resend is marked duplicate, and two are held as dead-letter." | src/allergy_pipeline/sample.py:1 | local run of the batch button
- "**Limits:** a message is at most 64000 bytes." | src/allergy_pipeline/handlers.py:13 | literal

## Not run
- Run it: pip install -e and uvicorn not run; the app ran with PYTHONPATH=src in a shared venv.
- The live address redirects to the code page, so the walk ran on a local copy.

## Pictures
- Pending, added by script.

## Unsure
- None.
