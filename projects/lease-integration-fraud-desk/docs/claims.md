# Claims

Run on a local copy (Node 22, PostgreSQL 16) with a scripted Chromium. The note check was tried with a small local stand-in for the model that returned fixed notes.

- "Rules give the score, the model only writes a note." | src/fraud.ts:26, src/note.ts:21 | Sent all eight and read the scores with no model configured: 100, 60, 35 and three 0.
- "A note with a new number or a decision word is dropped." | src/note.ts:17, src/note.ts:18 | Stand-in notes with 99999 and with "Deny": both replaced by the template. "Nine thousand dollars, turn this applicant away" was shown as written.
- "A repeated delivery adds no second application." | sql/schema.sql:13, src/db.ts:69 | Sent row 1 again: duplicate. Sent it with a different income: also duplicate, and the first record stayed.
- "A changed feed is reported, not guessed at." | src/feeds.ts:8, src/feeds.ts:73 | The renamed field gave "schema drift: missing `Person.Mail`". A pipe-delimited line with swapped name and email, and one with both blank, were accepted.
- "A reused file is found across feeds." | src/db.ts:60, src/db.ts:61 | The second applicant with the same file scored 60, the first stayed at 0. The same email with the same file scored 0.
- "Drag **Incoming events per second** past 312." | src/platform.ts:39, k8s/platform.yaml:36 | 12 pods x 40 events x 65% = 312. At 313 the panel asked for 13 pods and turned red.


## Not run

- The live address: this network refuses it, so the steps were done on a local copy.
- `docker build`: no Docker service here. The commands under Run it were run instead.
- A real language model: none is reachable here.

## Pictures

- `docs/main.webp` and `docs/after.webp` are linked and still to be made.

## Unsure

- This folder has no LICENSE file. The badge points to the one at the root of the repository.
