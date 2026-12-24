# Claims

Run on 24 December 2026 against the built app with a real PostgreSQL 16, with Chromium for the page and curl for the API.

- "**A repeated lab event changes nothing.**" | src/main/java/portal/PortalService.java:89 | pressed "Send the same event again": "Duplicate, ignored", still one row in Lab events. JUnit repeatedEventChangesNothing passes
- "Event ids must be unique across orders." | src/main/java/portal/PortalService.java:89 | sent id q1 to order 1, then q1 to order 2: the second answered "duplicate"
- "When six copies of one event were sent at the same moment, one was applied." | src/main/java/portal/LabEvent.java:9 | break attempt with six parallel curl posts to order 2: one "applied", one "duplicate", four HTTP 500. The order then held one event and one message
- "**News about an old tube is ignored.**" | src/main/java/portal/TestOrder.java:42 | pressed "Send late results for the old tube": "Out of date, ignored", stage unchanged. JUnit newsAboutARejectedTubeIsIgnored passes
- "**Late events do not move an order back.**" | src/main/java/portal/TestOrder.java:51 | JUnit lateEventCannotMoveAnOrderBack passes. Break attempt: results for the current tube while a redraw was needed were applied, and the patient view still asked for a new sample, as the README says
- "**Messages carry no health detail.**" | src/main/java/portal/PortalService.java:56 | JUnit messagesCarryNoHealthDetail passes, and the page showed the same sentence after each applied event
- "**Opening a record leaves a trace.**" | src/main/java/portal/PortalService.java:74 | opened both views and saw both lines in the list. JUnit everyReadOfARecordIsLogged passes. The worklist method has no log call, and the README says so
- "One headline, the next step, times to book, the expected date window and the five stages" | src/main/java/portal/Stage.java:8 | counted the stages in the patient view
- "four sample orders, written again at each start and by the reset button." | src/main/java/portal/PortalService.java:48 | counted the tiles after a reset

## Not run

- Every step on the live address https://genetic-test-status-portal-demo.tanglement.dev: the network policy of the session that wrote this refuses the host. The steps were walked in Chromium against the same code running locally.
- `docker build` with the Dockerfile: no Docker daemon in that session. The README does not print the command.

## Pictures

- `docs/main.webp` and `docs/after.webp` are pending. A script adds them later.

## Unsure

- Nothing left. Sentences that could not be shown were removed.
