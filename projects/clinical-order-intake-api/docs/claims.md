# Claims

- "The model is sent masked text." | src/main/java/intake/Intake.java:36 | drafted the sample request against a stub model and read the request it got: names and date replaced
- "Before a model call, code swaps common shapes of email, SSN, phone number, record number and date for tags, along with some names it has learned." | src/main/java/intake/Phi.java:28 | IntakeTest maskCoversIdentifierShapes; drafted against a stub model
- "This is pattern matching with gaps, so some names, dates and numbers reach the model as typed." | src/main/java/intake/Phi.java:9 | second reader sent accented names and other spellings: sent unmasked
- "The answer must be a pair the lab accepts." | src/main/java/intake/Intake.java:45 | stub returned prenatal-screen with urine, an array, wrong types and non-JSON: rules answered each time
- "An accepted pair can still be wrong: the model can call a pregnancy request tumor monitoring, and that is kept." | src/main/java/intake/Intake.java:46 | stub returned tumor-monitoring with tissue for "CL-2044 pregnancy screen": kept
- "A retry with the same key returns the first order." | src/main/java/intake/OrderService.java:39 | posted twice with key k1: 201 then 200 with the same id
- "This holds for a retry sent after the first answer, if the request still passes the checks and the app has not restarted." | src/main/java/intake/OrderService.java:32 | posted twice in turn: same id; checks run before the key lookup, and keys live in the in-memory database
- "A changed order that still passes the checks returns the first one under that key." | src/main/java/intake/OrderService.java:40 | posted key k1 again with prenatal-screen: 200, first order
- "Lab events move an order one step at a time." | src/main/java/intake/OrderService.java:90 | sent steps 3, 1, 1, 2, 4, then 1 with a new id: held, applied, duplicate, applied 2 steps, applied, stale
- "Order responses carry a token instead of the patient." | src/main/java/intake/OrderService.java:128 | read create and replay responses: patientToken, no name or birth date
- "The log is weaker and can hold a patient name." | src/main/java/intake/OrderService.java:36 | posted a bad order for a new name, then GET /api/log: name shown
- "a second press marks all five stale." | src/main/java/intake/OrderService.java:72 | second reader replayed twice for one order: five stale
- "Sends five status events out of order, with one repeat" | src/main/resources/static/index.html:90 | read the plan array and replayed it
- "Each entry for a new order or a status change is chained to the one before with SHA-256, cut to 16 characters." | src/main/java/intake/Audit.java:57 | GET /api/audit: hashes of 16 characters
- "Checks on an order: the clinician id looks like CL-1234, the patient name has at least 2 characters once trimmed and at most 120 as typed (an emoji can count as two), the birth date is in the past and at most 120 years ago, and the sample type fits the panel." | src/main/java/intake/OrderRequest.java:19 | posted a bad order: field errors returned
- "seven JUnit tests cover field errors, retries, event order, masking and the audit chain" | src/test/java/intake/IntakeTest.java:30 | gradle test passed
- "Tests: seven JUnit tests cover field errors, retries, event order, masking and the audit chain." | src/test/java/intake/IntakeTest.java:30 | gradle test passed
- "The page is then at http://localhost:8080." | Dockerfile:12 | default port of the app
- "Needs JDK 21 and Gradle." | build.gradle.kts:17 | gradle test bootJar with JDK 21

## Not run

- The live address was not reached: it answered 404 in the first session and this session's network refuses it. The Try it steps were run on a local copy, clicked through with Playwright, in the first session.
- `gradle test bootJar` was run with an extra init script that points at a Maven Central mirror, because the main one rate limited this machine.
- The Docker build was not run.

## Pictures

Pending.

## Unsure

Nothing.
