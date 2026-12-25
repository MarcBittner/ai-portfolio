# Claims

- "A keyword planner turns the question into tool calls." | src/signalmcp/planner.py:63 | local: weather question abstained with no tool; pytest 27 passed
- "A question the planner does not know is turned away or misread." | src/signalmcp/planner.py:85 | same run
- "A template replaces it for digits absent from the tool facts, a lower-case post id such as [forum:fr77], alone in its brackets, that no tool returned, or over 90 words." | src/signalmcp/agent.py:87 | python -m signalmcp.evalrun validator accuracy 1.0; MAX_WORDS = 90
- "Words are not checked, so a false claim can pass." | src/signalmcp/agent.py:92 | read validate: numbers compared as a set
- "The post search returns at most 10 posts and clips long text to 140 characters." | src/signalmcp/tools.py:13 | read MAX_LIMIT and SNIPPET
- "A post is counted as a duplicate when its platform and id match a stored one, or its platform, author and text do." | src/signalmcp/store.py:66 | local: burst sent twice, second time 0 accepted, 26 duplicate
- "A missing field, an unreadable time, a time over an hour past the data's clock or text over 1,000 characters after extra spaces are removed rejects a record." | src/signalmcp/ingest.py:72 | local burst: missing field, unparseable time, future, unknown platform each rejected once
- "The last 50 are kept, with their first 120 characters." | src/signalmcp/store.py:12 | read DEAD_LETTERS = 50 and str(raw)[:120]
- "On the first press, of 30 records, 24 are new, 2 are repeats and 4 are rejected, with reasons." | src/signalmcp/corpus.py:70 | local POST /ingest/burst: accepted 24, duplicate 2, rejected 4, sent 30
- "three different shapes" | src/signalmcp/corpus.py:36 | read _raw
- "A volume spike is flagged, with post ids." | src/signalmcp/tools.py:11 | local: after burst spike_days 2026-12-07 with three ids

## Not run

- Live demo steps: the demo is taken down (scripts/not-live-demos.txt); the steps were run against uvicorn on this machine through the API, not clicked in a browser
- `python -m signalmcp.server`: not run

## Pictures

none: no live demo to take them from
