# Claims behind the README

- "A request moves one stage at a time." | src/Entity/WorkItem.php:48 | sent the wrong stage's field to a request: refused; walked one request from Design to Live one call at a time
- "The server asks for an acceptance check, a branch name, test counts with no failures, then a documentation line." | src/Entity/WorkItem.php:50 | a short check, branch "main", 1 failed test and an empty line were refused
- "The limit: these are typed in, and nothing checks them against Git or a test run." | src/Entity/WorkItem.php:59 | the branch fix/does-not-exist and ten full stops were accepted
- "A release writes the change log." | src/Entity/WorkItem.php:83 | released on the live address: the line was first on the Time and billing page
- "The documentation line has at most 140 characters." | src/Entity/WorkItem.php:80 | PHPUnit testReleaseNeedsATerseDocumentationLine sends 141 characters: 422
- "The weekly limit is checked under a database lock." | src/Service/Desk.php:53 | eight 5 hour entries sent together on 8.5 hours: three accepted, 23.5 of 25
- "Documentation: A page for each of the three applications, with its change log" | src/Service/SampleData.php:42 | opened /apps/time-and-billing: 200

## Not run

- docker build: no Docker daemon here. The README does not print it.
- The eight entries were sent to PHP's built-in server with one worker, so they did not truly run at once. The lock was read in the code.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
