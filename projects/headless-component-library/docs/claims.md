# Claims

Each quoted sentence is in the README, with the code behind it and what was run against a local copy.

- "Changing the content system leaves the page as it is." | lib/sources.ts:101 | `npm test`, 7 tests passed; compared the preview before and after the switch: identical
- "An adapter for each system turns its entries into the same fields, and the components see only those." | lib/sources.ts:89 | `npm test`, 7 tests passed, for both sample pages
- "This was shown with sample entries in two formats, not with a live system." | lib/sources.ts:99 | read the code: entries are built from the sample pages
- "One list describes the components." | lib/model.ts:21 | read the editor, the checks and the table: they use this list
- "The editor, the checks and the library table are built from it, so a new length limit shows up in the checks without other edits." | lib/checks.ts:21 | read the callers of the list
- "A new field still needs a name in each adapter and a place in the component." | lib/sources.ts:29 | read the code: both name tables are written by hand
- "A gap blocks publishing, and a long text only warns." | lib/checks.ts:23 | `npm test`, 7 tests passed; emptied and filled fields on the page
- "A designer may accept a long heading, but a missing description leaves some visitors without the picture." | lib/checks.ts:27 | ran the long content test: long texts are advice
- "The checks look for presence, not quality: "image" passes as a description, and "Click here!" with an exclamation mark passes as a button." | lib/checks.ts:12 | typed both on the page: ready to publish
- "Hard content is one click away." | lib/stress.ts:3 | `npm test`, 7 tests passed; ticked Long content test
- "The switch puts in a long heading, a missing picture and a very long word, so a designer can see how the page copes." | lib/stress.ts:12 | ticked Long content test at phone width
- "It is one fixed set of texts, and a person has to look: no tool compares pictures of the page." | lib/stress.ts:3 | read the code
- "Tests: 7 tests cover both adapters, the checks, the long content and the client note." | test/library.test.ts:10 | `npm test`, 7 tests passed
- "Data: two sample pages with seven sections, written in `lib/content.ts`." | lib/content.ts:17 | counted the sections: four and three
- "The page opens on port 8080." | package.json:10 | `npm start` with `PORT` set for the test run

## Not run

- The live address: this environment's network refuses it, so the steps were done on a local copy. Whether the live copy runs the same code was not checked.

## Pictures

- `docs/main.webp` and `docs/after.webp`: pending, made later by a script.

## Unsure

- None. Sentences that could not be shown were left out.
