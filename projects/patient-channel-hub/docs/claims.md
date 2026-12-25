# Claims

Run on a local copy (`java -jar build/libs/app.jar` with `SERVER_PORT=8200`) with HTTP calls to the API and with the page in Chromium.

- "A resent record does not show twice." | src/main/java/channel/Hub.java:100 | posted one Communication twice, second time with new text: "added" then "duplicate", new text not on the timeline; pressed Deliver Lakeside feed twice: timeline unchanged; `gradle test` (50 concurrent deliveries add 4) passed
- "A record under an unlinked patient ID stays off the timeline." | src/main/java/channel/Hub.java:111 | page: HC-9921 and HC-5550 held, not on the timeline; Link to Dana refused for HC-5550, accepted for HC-9921. Tried to break: an ID with another name and the same birth date linked; a preset ID with a wrong birth date on its Patient resource was still added; a new birth date from the source let a linked ID be moved to the other person. All three are stated as limits
- "A confirmation waits out an EMR outage." | src/main/java/channel/Hub.java:215 | EMR offline, Confirm visit: retrying, 0 received; back online: delivered, 1 received. Confirmed again, also after a version 2 of the visit: still one write-back, so the later change is stated as a limit
- "Calls under `/api` check the caller's token." | src/main/java/channel/Security.java:88 | no token 401, edited token 401, wrong scope 403, other patient 403, other source 403, unlisted /api path 403; decoded a token: exp minus iat is 600 seconds
- "A signed token carries a 10 minute expiry, scopes and, where needed, one patient or source system." | src/main/java/channel/Security.java:76 | decoded the patient token: 600 seconds, patient p-100
- "It is queued once per visit and retried with growing gaps." | src/main/java/channel/Hub.java:215 | read the delay formula; page showed attempts rising while offline
- "It keeps up to 100 entries, until a reset." | src/main/java/channel/Hub.java:20 | read the trim loop in record() and audit.clear() in reset()
- "The store holds at most 300 clinical records; past that, new ones are rejected until a reset." | src/main/java/channel/Hub.java:19 | posted 350 records: the last ones came back "demo store is full, press Reset demo"
- "Once 300 Patient resources are stored, later ones, updates included, are not kept." | src/main/java/channel/Hub.java:86 | read the size check in apply(); a second reader saw a new birth date ignored past the limit
- "a bundle holds at most 50 entries." | src/main/java/channel/Hub.java:18 | posted 51 entries: HTTP 400

## Not run

- The live address: this session's network refuses the host, so the Try it steps were run on the local copy only.
- `gradle test bootJar` was run on a copy of the folder, with an extra Gradle init script (outside the repository) that points at a Maven Central mirror, because repo1.maven.org refused jar downloads from here. 8 tests passed.
- `docker build`: not run; the README does not print it.

## Pictures

- pending: docs/main.webp and docs/after.webp

## Unsure

- Nothing kept that was not tried or read in code.
