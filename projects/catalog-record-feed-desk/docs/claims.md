# Claims behind the README

- "A message with a missing field is parked with its reason." | src/main/java/desk/FeedService.java:66 | posted {"recordId":"T"}, [] and null: parked with problems
- "The limit: some input is refused and not stored, such as broken JSON, a message over 4,000 characters, or any message once the log is full." | src/main/java/desk/ApiController.java:53 | posted "nope" (400) and a 4,100 character message (413)
- "An older revision does not overwrite a newer one." | src/main/java/desk/FeedService.java:86 | posted revision 1 of C-1001 after revision 1 was held: superseded; JUnit keeps the newer title
- "A record with an empty title stays parked." | src/main/java/desk/Contract.java:32 | preview and replay left C-2006 parked
- "A message can be kept as a test." | src/main/java/desk/FeedService.java:179 | saved C-1001 on the live address: Fail, then Pass after replay
- "A preview does not write." | src/main/java/desk/FeedService.java:160 | JUnit previewChangesNothing: 11 still parked afterwards
- "Limits: the message log takes 300 entries, counting the sample ones." | src/main/java/desk/FeedService.java:62 | read the branch, not run

## Not run

- docker build: no Docker daemon here. The README does not print it.
- The 300 message limit was not reached.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
