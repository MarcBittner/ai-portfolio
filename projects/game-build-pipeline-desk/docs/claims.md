# Claims

- "Failures are ranked by build hours lost, rounded to a tenth, not by count." | src/buildpipe/pipeline.py:126 | live table order 24.9, 11.3, 9.8 hours; pytest ranking test
- "A cause is read from the log line by a text pattern." | src/buildpipe/pipeline.py:35 | read classify(); live rows grouped by cause
- "An added check stops that fault at Validate until the data is reset." | src/buildpipe/pipeline.py:49 | live: PS5, Xbox, Switch failed at Validate after 4 min
- "The night plan gives each job to the agent of its kind that is free first." | src/buildpipe/schedule.py:28 | read plan(); pytest no-overlap test
- "A failed build has no artifact to send." | src/buildpipe/pipeline.py:106 | pytest: send of a failed build gives 409; live rows with failed builds showed no buttons
- "Under **3. Tonight's full rebuild (starts 20:00, needed by 07:00)**, the last build finishes at 08:37, too late." | src/buildpipe/schedule.py:45 | live page
- "Tick **Shared asset cache**: it finishes at 03:46 for $210 more a month." | src/buildpipe/schedule.py:12 | live, cache ticked
- "Untick it and set **Windows build agents** to 6: it finishes at 05:19." | src/buildpipe/schedule.py:25 | live, 6 agents, cache off
- "PS5, Xbox and Switch stop at Validate after 4 minutes." | src/buildpipe/catalog.py:11 | live Run the pipeline

## Not run
- Docker image: not built (no image builds on this machine).

## Pictures
pending (added by the program)

## Unsure
none
