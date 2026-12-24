# Claims in the README of enclave-identity-threat-desk

- "Detection is rules with evidence, not a model. Five fixed rules cover guessing, session reuse, self-granted roles, host hopping and agents outside their delegation. An analyst can check each finding by hand. Each kind is raised once per account until a reset, so a second burst of guessing adds no new card." | src/main/java/desk/Detector.java:32, src/main/java/desk/Detector.java:92 | JUnit theMorningRaisesExactlyTheFiveAttacks passed. Fed the Detector three separate bursts of six failures and a success: one finding, which is the limit stated
- "A response changes what happens next. A suspended account, a revoked session or a hold on new hosts turns the next matching event into a denial. Without a response the same events are allowed. The hold is blunt: it refuses new sign-ins from that account on known machines too." | src/main/java/desk/Desk.java:97, src/main/java/desk/Desk.java:102 | Local app: four responses then Play next 10 minutes gave 4 denied; with no response, 0 denied. Read the hold: it applies to the SIGN_IN type whatever the host
- "More threads do not change the answer. Events of one account go to the same thread, so they stay in order. The replay checks the findings against a run on one thread. Its events are mostly routine sign-ins, so it exercises the guessing rule and little else." | src/main/java/desk/Pipeline.java:30, src/main/java/desk/Scenario.java:92 | Run replay on 4 and on 8 threads in the local app: 7 findings each, identical to the single-thread run. JUnit parallelLanesMatchOneThread passed
- "An edited audit entry shows up offline. Someone who rewrites the whole log from the start, or drops the last entries, is not caught. That needs the latest hash kept elsewhere." | src/main/java/desk/AuditLog.java:28, src/main/java/desk/Server.java:97 | Test with a tampered copy in the local app: broken at entry 1. Built a new log from the start with false entries: firstBroken returned 0, which is the limit stated
- "Little to carry in. The server needs Java and no added libraries, and the page loads nothing from outside. Building it and running the tests still needs Gradle and JUnit." | build.gradle:9, src/main/java/desk/Server.java:187 | Read build.gradle: only test dependencies. Loaded the page in Chromium: requests went to the local server only
- "Under Audit log, press Verify chain: the 8 entries match their hashes." | src/main/java/desk/Server.java:102 | Did the four responses and Play next 10 minutes, then Verify chain: all 8 entries match
- "8 tests cover the five findings, thresholds, denials, threads, posture, tampering and the HTTP routes." | src/test/java/desk/DeskTest.java:23 | Ran the suite: 8 tests successful, 0 failed
- "The hash of each entry is worked out from its own number, time and text plus the hash of the entry before it." | src/main/java/desk/AuditLog.java:18, src/main/java/desk/AuditLog.java:41 | Built a log of four entries and changed the text of each in turn: firstBroken named the changed entry each time. An entry holds only its own hash; the first one uses an empty text as the hash before it

## Not run

- The live address: this network refuses it, so the Try it steps were done on a local copy of the same code instead.
- gradle test as printed: the package server returned "not found" for JUnit files through this network. The same 8 tests were compiled and run with the JUnit console launcher instead.
- gradle run, docker build and docker run were run. The Docker build ran with this sandbox's proxy certificate added to a scratch copy of the Dockerfile.

## Pictures

- docs/main.webp and docs/after.webp are pending: a later script takes them. None were made here.

## Unsure

- Nothing left in the README that could not be shown in the code or a local run.
