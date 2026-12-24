# Claims

- "A held message is routed again from its stored text." | src/main/java/desk/Desk.java:131 | sent "Unknown facility code", registered LKVW in the page: notice "Alert routed to Priya Raman"
- "An accepted new message is stored with outer whitespace trimmed." | src/main/java/desk/Desk.java:54 | GET /api/messages/{id} showed the raw text and "Stored raw message" as first step; code order insert then process
- "A message the parser refuses is not saved." | src/main/java/desk/Desk.java:41 | posted "hello" and a time with seconds: 422 errors, message count did not rise
- "A resent message does not make a second alert." | src/main/java/desk/Desk.java:43 | pressed Send message twice: "Already received as message 8. No second alert."
- "The limit: a different event that reuses the same pair is ignored too." | src/main/java/desk/Desk.java:45 | posted an A01 for another patient under a used control id: DUPLICATE
- "Two patients with one name and birth date wait for a person." | src/main/java/desk/Desk.java:83 | sent "Two patients, one name": held with two choices
- "The limit: a match on record number and birth date does not check the name." | src/main/java/desk/Desk.java:72 | posted MRN1006 with its birth date and name WRONG^PERSON: ROUTED to Priya Raman
- "Urgency and follow-up time come from fixed rules." | src/main/java/desk/Rules.java:11 | drove samples: emergency discharge due in 48 h rule, emergency arrival due in 2 h; gradle test RulesTest passed
- "The server rejects a skipped step." | src/main/java/desk/Desk.java:157 | POST state CONTACTED on an open alert: "Only an alert in state ACKNOWLEDGED can move to CONTACTED"
- "A very long patient class or event type returns a server error." | src/main/resources/schema.sql:25 | posted a 400 character patient class: HTTP 500; event type shares the same 300 character step column (not posted separately)
- "the demo holds 300 messages, then asks for a reset." | src/main/java/desk/Desk.java:51 | posted until received was 300: next new message got "The demo is full. Press Reset sample data."

## Run

- Run it block: web build and copy run as printed; `gradle test` (9 tests, 0 failures) and `gradle bootRun` run with an extra init script pointing Gradle at a mirror of Maven Central, because this session could not fetch some artifacts from the default repositories. Bootrun used SERVER_PORT=8100.
- Try it steps 1 to 5: run with a browser against the local app, all as written.

## Not run

- Live address: blocked by this session's network.
- Dockerfile: not built.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

None.
