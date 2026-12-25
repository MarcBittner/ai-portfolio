# Claims checked

- "The bookmark moves at the end of a good run." | src/member_sync/pipeline.py:92 | live demo step 2: AdvanceWatermark Skipped and 70 changes still waiting after the failed run
- "A run marked failed resumes." | src/member_sync/pipeline.py:115 | live demo step 3: CopyCoreChanges shows Reused
- "A bad row is held and the others load." | src/member_sync/quality.py:18 | live demo step 3: three rows held, records built
- "The merge rules are written in one SQL statement." | src/member_sync/pipeline.py:68 | live demo step 3: 57 records, 10 held by both systems; pytest 7 passed
- "A released row is checked again." | src/member_sync/pipeline.py:147 | live demo step 5: C-0007 released; local TestClient release of the balance row with inf answered 500 and so did the next state call
- "The count of changes waiting is 70." | src/member_sync/data.py:32 | live demo step 1

## Not run

- git clone, the venv line, pip install -e and uvicorn: the same dependencies were installed into a separate environment and pytest was run from the project folder; the Try it steps were done on the live demo.

## Pictures

pending

## Unsure

- none
