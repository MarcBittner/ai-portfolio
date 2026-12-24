# Claims

Each quoted sentence is in the README, with the code behind it and what was run against a local copy.

- "A folder that would open up blocks the move." | apps-script/Migrate.gs:118 | `npm test`, 9 tests passed; pressed Run next batch before deciding: refused
- "The script compares the folder with the site and looks for outside guests." | apps-script/Permissions.gs:32 | `npm test`, 9 tests passed
- "It looks at folders, not at access set on single files, and a folder that is both narrower and shared with a guest is only asked the first question." | apps-script/Permissions.gs:63 | ran the plan with both cases added: the file was not listed, and the guest kept access
- "A batch can stop and carry on." | apps-script/Migrate.gs:148 | `npm test`, 9 tests passed; ran three batches
- "It saves its place after each item, and the copy carries the id of the original, so a second try skips it." | apps-script/Migrate.gs:57 | ran the batches: the log shows a retry, a saved place and a skipped item
- "This was run against a stand-in for the drive, not a real account." | server/google.js:2 | read the code: the services are in memory
- "The check reads the drive, not the log." | apps-script/Verify.gs:19 | `npm test`, 9 tests passed; ran the check after the move
- "It compares size, checksum and access, and lists what differs." | apps-script/Verify.gs:43 | ran the check: 5 items listed, then 3 after two recopies
- "A file changed at the source after the inventory was taken is missed until the inventory is taken again, and an item marked as done by hand is not checked." | apps-script/Verify.gs:40 | read the code: the check compares with the stored inventory; handled items are skipped
- "The new form answers as the old one did." | apps-script/PurchaseRequest.gs:24 | `npm test`, 9 tests passed; opened the form tab: 7 of 7 cases match
- "Recorded answers of the old form are run through the new rules on the page." | server/desk.js:78 | opened the form tab: the cases match
- "It proves the 7 recorded cases, and a rule that none of them touches could still differ." | server/sample.js:43 | counted the cases
- "The page opens on port 8080." | server/index.js:64 | `npm start` with `PORT` set for the test run
- "Tests: 9 tests cover the plan, the batches, the check, the access choices and the form." | test/desk.test.js:25 | `npm test`, 9 tests passed

## Not run

- The live address: this environment's network refuses it, so the steps were done on a local copy. Whether the live copy runs the same code was not checked.
- A move on a real account: none was available.

## Pictures

- `docs/main.webp` and `docs/after.webp`: pending, made later by a script.

## Unsure

- None. Sentences that could not be shown were left out.
