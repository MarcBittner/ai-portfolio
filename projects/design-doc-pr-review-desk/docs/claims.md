# Claims

- "You see its design doc, five findings and five outlined lines." | src/review.ts:40 | ran the app locally in Chromium: "Review findings (5)", 5 elements with class hit (server lines 4 to 7, web line 3)
- "A finding carries its reason." | web/main.tsx:26 | pressed Post as comment on the first finding; the comment under line 4 held the teaching sentence
- "Each of the five rules has a short message and a teaching note, and posting a finding puts that note on the line." | src/review.ts:7 | read the rule table (5 entries); posted one finding in Chromium
- "SQL joined with `+` passes, and so does a log call other than `console.log`." | src/review.ts:9 | ran reviewPr on a concatenated SELECT and on console.error(email): no findings, verdict approve
- "Missing process stops a change." | src/review.ts:53 | opened #102 in Chromium: request changes with two process lines
- "A pull request gets \"request changes\" if it changes code with no test file, names no design doc, or adds more than 200 lines." | src/review.ts:48 | ran reviewPr on 201 added lines: request-changes; opened #102
- "Limit: the app checks that a doc is named." | src/review.ts:47 | ran reviewPr with designDoc "X", which matches no doc: no design doc complaint
- "A comment has to point at a line in the diff." | src/app.ts:32 | POST line 99 on #101: 400 "that line is not in the diff"
- "Limit: removed and unchanged lines in the diff are accepted too." | src/app.ts:32 | POST on the removed line 1 of #102: 201
- "An undecided draft with no pull request stays a draft." | src/app.ts:44 | pressed Accept on DD-11: refused, status stayed draft
- "All visitors of that server see them, and a restart clears them." | src/app.ts:5 | second browser context saw "1 comment" on #101
- "A comment is cut to 600 characters, and a JSON body over 20 KiB is rejected." | src/app.ts:34 | read the code; limit also at src/app.ts:7

## Not run

- The live address: it answers with a redirect to the source folder on GitHub, so the Try it steps were run on a local build (npm ci, typecheck, test, build, start).

## Pictures

Pending. main.webp: pull request #101. after.webp: Design docs after pressing Accept on the draft.

## Unsure

Nothing.
