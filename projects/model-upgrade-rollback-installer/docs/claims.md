# Claims, for the reviewer

- "Other wording gets through: \"worked fine\" after a rollback is accepted." | src/upgrader/llm.py:56 | llm.contradicts("The upgrade worked fine and the new version is running.", "rolled back") returned False
- "Code decides to block, switch or roll back." | src/upgrader/upgrade.py:86 | run() takes no model input; live app, eight runs from the page without the note button
- "The note button runs the upgrade again and describes that run." | src/upgrader/api.py:78 | read in code: the note route calls llm.note(_run(body))
- "A migration containing DROP, RENAME, DELETE, TRUNCATE or UPDATE is refused." | src/upgrader/upgrade.py:14 | live app, "Release drops a column": blocked; ALTER COLUMN ... TYPE does not match the pattern
- "Indexes and triggers are not part of the hash, and a crash mid-run does not trigger a rollback." | src/upgrader/store.py:38 | read in code: the hash reads type='table' only; rollback is called only on failed checks
- "Four invented sites, plus a menu of faults to inject" | src/upgrader/sites.py:5 | live app, four site buttons and the Break something menu

## Not run

None of the Try it steps. All were done on the live address with a browser.
The five commands were run on a copy of the folder with Python 3.13: 14 tests passed, the labelled runs passed, `/health` answered.
The check ran with --no-net: github.com pages answer 403 from this session.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing kept that was not tried or read in the code.
