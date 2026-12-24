# Claims checked for README.md

The app ran with `dotnet run`. A browser script did the Try it steps, and requests were sent straight to the API.

- "The service checks the stage rules, not the page." | src/CaseService/Domain.cs:49 | Sent a jump from Intake to Filing to the API: 422 with three codes. Recorded Form 2848 with no document: accepted.
- "A save from an old copy is refused." | src/CaseService/Program.cs:233 | Sent version 0 in the page: 412.
- "Of six saves sent at once from one version, one went through." | src/CaseService/Program.cs:239 | One 200 and five 412.
- "An assignment and its message are saved together." | src/CaseService/Program.cs:167 | Assigned with the provider down: the message gave up after 4 attempts. Pressed Redeliver: delivered. The shared transaction was read in the code, and no crash was forced between the two writes.
- "Audit rows refuse edits and deletes." | src/CaseService/Store.cs:29 | Ran UPDATE and DELETE on the database file: both refused. Dropped the trigger: the update went through, then it was rolled back.
- "The message is delivered on the third attempt." | src/CaseService/Program.cs:166 | Read in the page.
- "Who did what, including most refused steps" | src/CaseService/Program.cs:252 | A refused assignment and a refused stage are listed. A save from an old copy is not.
- "Case edits and assignments name the version they started from; notes and calls do not." | src/CaseService/Program.cs:226 | Sent an edit and an assignment with no version: 428. Sent a note and a call with no version: 201.
- "A retried note or call is not added twice." | src/CaseService/Store.cs:111 | Sent eight copies of one note at once: one activity, seven replays. Sent the note with two keys: two activities. Sent a call twice: 201, then 200. The same call number in other letter case is a new call.
- "It adds only a "replayed" line to the audit trail." | src/CaseService/Store.cs:121 | Sent a note and a call again, and the note with a space after its key: the same activity number, and one replayed row for each.
- "a refusal by the service's own checks has a code, a message and a trace id." | src/CaseService/Program.cs:264 | Sent no user, an unknown case, an old version, no version and a used key: each had the three. The list of broken rules was empty.
- "A refused stage change also lists the broken rules." | src/CaseService/Program.cs:132 | Sent a jump from Intake to Filing: 422 with three rules.
- "A malformed body or an unknown address gets an empty reply, with the trace id in a header." | src/CaseService/Program.cs:16 | Sent broken JSON and no body: 400. An unknown address: 404. The replies were empty, with X-Trace-Id. So were those for a wrong content type, a wrong method and a body that is too large.

## Not run

- The live demo: this network refuses the address. The steps ran on a local copy.
- The Docker build: no image was built.

## Pictures

- docs/main.webp and docs/after.webp are pending.

## Unsure

- scripts/live-urls.json lists another host name for the live demo than the one linked here. Neither could be opened.
