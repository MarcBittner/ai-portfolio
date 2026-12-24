# Claims

- "**A killed run carries on from saved steps.**" | src/runplane/agents.py:164 | kill run on the live page: attempt 2, one issue on record
- "Saved model replies and tool results are reused, and filing carries a key so a retry does not file again." | src/runplane/agents.py:164 | live page: already applied by an earlier attempt; not repeated
- "**The kernel limits agent code.**" | src/runplane/jail.py:42 | all nine samples on the live page
- "**Model output is checked before use.**" | src/runplane/agents.py:34 | read check_sql, check_report, check_patch; eval model output checks 6/6
- "With fair sharing the quiet tenant's mean wait falls from 40 s to 0, and the busy tenant's rises from 15 s to 35 s." | src/runplane/scheduler.py:14 | Compare schedulers on the live page
- "2 s of processor time, 128 MB of address space and 20 s of clock time." | src/runplane/jail.py:11 | live page shows the same limits
- "2 worker processes by default." | src/runplane/api.py:18 | read
- "Requests that arrive one at a time are turned away when 8 runs are queued or running." | src/runplane/api.py:114 | read start()
- "A tenant gets at most 2 running at once." | src/runplane/scheduler.py:3 | read pick()
- "A model's patch is run without that refusal." | src/runplane/agents.py:63 | read check_patch(): sandbox.run without require

## Not run

- The image build from the Dockerfile.

## Pictures

pending

## Unsure

None.
