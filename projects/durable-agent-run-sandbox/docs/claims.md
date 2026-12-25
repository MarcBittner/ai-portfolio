# Claims

- "**A killed run carries on from saved steps.**" | src/runplane/agents.py:164 | kill run on the live page: attempt 2, one issue on record
- "Saved model replies and tool results are reused, and filing carries a key so a retry does not file again." | src/runplane/agents.py:164 | live page: already applied by an earlier attempt; not repeated
- "**The kernel limits agent code.**" | src/runplane/jail.py:47 | tests/escape_check.py: every escape refused, all nine samples as expected
- "**Model output is checked before use.**" | src/runplane/agents.py:34 | read check_sql, check_report, check_patch; eval model output checks 6/6
- "With fair sharing the quiet tenant's mean wait falls from 40 s to 0, and the busy tenant's rises from 15 s to 35 s." | src/runplane/scheduler.py:14 | Compare schedulers on the live page
- "2 s of processor time, 128 MB of address space and 20 s of clock time." | src/runplane/jail.py:9 | live page shows the same limits
- "2 worker processes by default." | src/runplane/api.py:18 | read
- "Requests that arrive one at a time are turned away when 8 runs are queued or running." | src/runplane/api.py:121 | read start()
- "A tenant gets at most 2 running at once." | src/runplane/scheduler.py:3 | read pick()
- "Where the lock cannot be set nothing runs, a model's patch included, and the verdict says so." | src/runplane/sandbox.py:45 | tests/test_lock.py: test_nothing_runs_where_the_lock_cannot_be_set
- "Threads do not work in submitted code." | src/runplane/jail.py:16 | tests/test_runplane.py: test_threads_are_refused_and_named
- "A program that prints more than 1 MB is ended." | src/runplane/sandbox.py:14 | tests/test_lock.py: test_too_much_output_ends_the_run

## Not run

- The image build from the Dockerfile.

## Pictures

pending

## Unsure

None.
