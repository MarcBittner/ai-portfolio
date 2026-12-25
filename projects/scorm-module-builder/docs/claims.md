# Claims checked

- "The same storyboard gives the same package bytes." | src/zip.js:14 | posted public/sample.txt to /api/package twice, a second apart: identical sha256
- "A failed check or a storyboard error stops the zip download." | src/server.js:57 | posted a low-contrast accent and, separately, an unreadable line: both 422
- "The server checks again when the zip is asked for and answers with status 422." | src/server.js:57 | same two requests
- "The test system refuses some bad calls." | public/lms.js:28 | called createLms(false): write before initialise "false", status "done" "false", score 101 "false", unknown key "true"
- "It rejects a value written before initialising or after finishing, a raw score outside 0 to 100 and, in SCORM 1.2, an unknown lesson status." | public/lms.js:28 | same script
- "a storyboard over 64 KB is refused" | src/server.js:38 | test "server blocks packaging until the checks pass" posts 70000 bytes: 413
- "all 6 passing" | src/check.js:28 | Try it step 1 on the live address
- "Two checks fail, one of them names slide 1" | public/app.js:59 | Try it step 3 on the live address

## Not run

Every Try it step was run on the live address; npm test passed 8 of 8 and npm start served the API locally.

## Pictures

Pending.

## Unsure

Nothing.
