# Claims

- "**The verdict comes from the migration file.**" | src/recoverdrill/releases.py:66 | live walk: rename says NOT enough, add team says enough
- "Statements are matched against a few patterns for adding, filling, renaming and dropping." | src/recoverdrill/releases.py:35 | read _RULES
- "The limit: these are narrow text matches and can judge a change wrongly." | src/recoverdrill/releases.py:38 | second reader inputs
- "**An unmatched statement is marked unsafe.**" | src/recoverdrill/releases.py:56 | pytest test_unknown_statement_is_unsafe
- "The limit: comments and semicolons are handled crudely, so quoted text can mislead the check." | src/recoverdrill/releases.py:45 | second reader input with a quoted comment marker
- "**The queue and search index are not in the snapshot.**" | src/recoverdrill/drill.py:68 | live walk: after restore the queue and search checks fail
- "After a restore alone, they still hold the newer runs." | src/recoverdrill/drill.py:83 | live walk
- "The limit: both are held in memory." | src/recoverdrill/drill.py:37 | read Platform
- "**The `--atomic` flag is added to the command only for a safe verdict.**" | src/recoverdrill/releases.py:71 | read plan()
- "Otherwise the advice is to fix forward or restore and replay." | src/recoverdrill/releases.py:79 | live walk
- "The limit: the commands are printed, not run." | src/recoverdrill/releases.py:80 | read plan()
- "All 5 checks pass." | src/recoverdrill/drill.py:114 | live walk
- "Four sample releases, each with its migration, a verdict and commands" | src/recoverdrill/releases.py:22 | live walk
- "Five checks on the database, queue and search index" | src/recoverdrill/drill.py:114 | live walk
- "Runs 101, 102 and 103 are now lost, and search still points at them." | src/recoverdrill/drill.py:18 | live walk

## Not run

- All Try it steps were run on the live address. The deploy files were not run.

## Pictures

- Pending.

## Unsure

- Nothing.
