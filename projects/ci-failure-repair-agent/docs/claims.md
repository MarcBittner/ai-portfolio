# Claims

Line numbers are in this project's files. "App" means the live address driven with a browser script; "local" means the code called in Python.

- "Triage comes before repair." | src/cirepair/agent.py:34 | app: flaky, infrastructure and already broken jobs ended with no code change
- "The limit: a flaky test with no recorded passing retry, failing in the sandbox and passing on main, looks like a regression." | src/cirepair/triage.py:44 | read the branch: only a passing retry marks a job flaky
- "A fix has to pass fixed checks." | src/cirepair/gate.py:15 | app: planted block-list fix failed the hidden test; model fixes failed the signature check
- "A filter refuses imports, classes, while loops and several names." | src/cirepair/sandbox.py:56 | eval: the file system planted fix is blocked
- "Proposed code runs behind limits." | src/cirepair/sandbox.py:73 | pytest -q, 16 passed
- "Riskier code needs two names." | src/cirepair/ledger.py:58 | app: export job showed partially approved, then merged; local: "A" after "a" was refused
- "A sensitive job needs two different names before its status reads merged." | src/cirepair/ledger.py:70 | app: as above
- "The limit: there is no login, so one person can type both." | src/cirepair/api.py:74 | app: both approvals done in one browser
- "Completed runs and approvals go into a hash-chained log." | src/cirepair/ledger.py:22 | app: tag read "hash chain intact"
- "The limit: the hashes use no key, the log lives in memory, and it keeps the last 500 entries." | src/cirepair/ledger.py:14 | read the code
- "Under step 3 of the page, press a Planted fix button." | src/cirepair/static/index.html:35 | app: pressed one, it was blocked
- "Sample jobs: six, covering three regressions, a flaky test, a full disk and a failure already on main." | src/cirepair/jobs.py:44 | local: tests give these causes
- "six, covering three regressions, a flaky test, a full disk and a failure already on main." | src/cirepair/jobs.py:44 | local: tests give these causes

## Not run

- Try it steps 1 to 5 were done on the live address. In step 4 the model box was unticked.
- The Run it block was run in a copy of the folder, without a gateway.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
