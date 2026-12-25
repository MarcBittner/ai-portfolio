# Claims

- "**Targets start at the customer's path.**" | src/journeygate/slo/account-access.yaml:20 | read the file
- "**A page needs a long and a short window both burning fast.**" | src/journeygate/telemetry.py:80 | live demo: page showed 20.1x and 120x
- "**The screen and the pipeline command call one gate function.**" | src/journeygate/__main__.py:23 | read; test_pipeline_command_blocks_a_regression passes
- "**The server refuses traffic for a build whose gate has not passed.**" | src/journeygate/state.py:91 | test posts promote before the gate and gets 409
- "**A passed gate is not a promise.**" | src/journeygate/state.py:21 | live demo: 4.12.1 passed, then paged
- "It is blocked: the slowest requests are 35% slower." | src/journeygate/state.py:18 | live demo showed +35%
- "For the fastest rule both the last hour and the last five minutes must be at 14.4 times the allowed rate." | src/journeygate/slo/account-access.yaml:30 | read

## Not run
- The pip line was checked in a separate virtual environment at the end of the batch.

## Pictures
pending

## Unsure
none
