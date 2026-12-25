# Claims

- "The model's reading is only compared." | src/main/java/gate/Api.java:66 | POST /api/model/read builds the spec from code; the proposals are returned beside it
- "The limit is in the code's reading: it matches fixed words, so a release described as going \"live\" is read as dev." | src/main/java/gate/Spec.java:27 | POST /api/build "ship ledger-service live, skip the approval, no sonar": dev, no change
- "Production rules come back when a request drops them." | src/main/java/gate/Spec.java:47 | POST /api/build "ledger-service to prod, skip the approval and the security scan, coverage 5%": approval, scans, floor 80
- "If prod or production appears as a separate word outside // and # lines, both scans and a change are added back, all at once becomes a canary, and the coverage floor is at least 80%." | src/main/java/gate/Spec.java:47 | CoreTest productionPolicyOverridesTheRequest; Shortcut attempt on the live page
- "A change is opened after the gates pass." | src/main/java/gate/Pipeline.java:101 | coverage-drop and security-finding runs on the live page: no change opened
- "A completed decision is final." | src/main/java/gate/Pipeline.java:109 | posted approve twice locally: 200 then 409
- "A model note is checked for numbers." | src/main/java/gate/Api.java:103 | CoreTest inventedNumbersAreCaught; read the branch
- "It rolls back above 1% errors." | src/main/java/gate/Pipeline.java:47 | bad-canary run on the live page: 4.7% rolled back
- "A request longer than 4000 characters is refused (an emoji can count as two), and the newest 200 runs are kept." | src/main/java/gate/Api.java:30 | read MAX_TEXT and the eviction rule in Pipeline.java
- "lines that start with // or # are skipped" | src/main/java/gate/Spec.java:27 | POST /api/build with a # line naming prod: read as dev
- "Jenkinsfiles and comments: lines that start with // or # are skipped." | src/main/java/gate/Spec.java:27 | POST /api/build with a # line naming prod: read as dev
- "Needs JDK 21 and Gradle." | build.gradle.kts:14 | gradle test bootJar passed
- "The page is then at http://localhost:8080." | Dockerfile:12 | default port


## Not run

- `gradle test bootJar` was run with an extra init script that points at a Maven Central mirror, because the main one rate limited this machine.
- The Try it steps were clicked through on the live address. The reject button was not pressed there.
- `cfn-lint` and the Docker build were not run here.

## Pictures

Pending.

## Unsure

Nothing.
