# Claims

Run locally on 2026-12-24 with Node 22: `npm ci`, `npm run typecheck`, `npm test` (22 passed), `npm start`. The nine-step guided walk on the page was run to the end as well.

- "The agent offers two times and books the second." | test/runtime.test.ts:15 | did step 1 in the local app: booked for 10:00, the second time offered
- "The agent sends the caller to the on-call vet and ends the call without booking." | src/tools.ts:175 | did step 2 in the local app and read the reply; test "emergency goes to triage and a warm transfer, never to booking" passes
- "The saved booking goes through and one text is listed." | src/tools.ts:128 | did steps 4 and 5 in the local app: "1 booked", one confirmation text; a second press said "Nothing queued."
- "No language model is used." | src/runtime.ts:150 | read the runtime: intents are regular expressions, and no file calls a model
- "Fixed word rules stand in for one, and each step they ask for passes the same checks a model's would." | src/tools.ts:195 | test "tool arguments are validated like model output: unknown keys and bad enums are rejected" passes
- "**Account requests wait for the right ZIP code.**" | src/tools.ts:216 | step 3, and test "an account tool called before verification is denied by the runtime, not by the prompt" passes; three new calls each gave two more tries
- "Phrases such as "ate chocolate" or "collapsed" lead to the vet." | src/runtime.ts:151 | sent "my dog ate chocolate", "My dog ATE  CHOCOLATE", "he collapsed" and "COLLAPSED": each escalated; odd ones "my dog got chocolate", "chocolate, he ate it" and "he is collapsing": not understood; "he drank bleach": not understood; "my neighbor's dog collapsed": blocked
- "**In a clinic outage, a known caller's booking waits.**" | src/tools.ts:127 | steps 4 and 5; also took the waiting time by hand before the replay: 0 booked, 1 lost its slot, an apology text and a staff task
- "It is booked once when the system returns." | src/world.ts:87 | system set to down, one booking saved, then three replays at the same moment: one new visit and one text
- "A new caller goes to the front desk, unbooked." | src/runtime.ts:400 | unknown number, name and pet given, system down and then slow: handed off both times, 0 waiting bookings, 1 staff task
- "**An edited audit entry is found.**" | src/audit.ts:45 | pressed "Edit a past entry": the check failed at that entry; the chain has no outside anchor, read in the code
- "Someone able to rewrite the whole record could still hide a change." | src/audit.ts:24 | changed an entry and recomputed each hash after it: the check passed
- "**Phone and card numbers are cut from the stored transcript.**" | src/redact.ts:12 | a voice turn with 415-555-0142 and 4111 1111 1111 1111 together: neither in the transcript
- "A phone number without spaces or dashes stays in." | src/redact.ts:12 | sent 4155550142 and +14155550142: both left in; (415)555-0142 and a number with two spaces were left in too
- "Raw words from voice webhooks stay in memory." | src/api.ts:25 | sent a signed voice turn with a phone and a card number and read the keys of the repeat list: both numbers were there; a text message with an id left only its id
- "The signature is checked before the agent runs." | test/server.test.ts:41 | pressed the three webhook buttons: accepted, rejected, repeated with 0 new turns
- "An owner with one pet gets that pet booked, even after naming another." | src/runtime.ts:11 | the owner of one pet asked for shots for another name and was offered a visit for their own pet

## Not run

- Live address: this session's network refuses it. All Try it steps were done in a browser on the local build.
- Dropping the least recently used clinic after 40: read in the code, not forced.

## Pictures

Pending. `docs/main.webp`: after Try it step 1. `docs/after.webp`: after step 5.

## Unsure

Nothing.
