# Claims in the README of pod-release-commitments

- "The odds come from past pace, not from a typed date. The page plays the release 4000 times, drawing each week from the team's last eight weeks of finished work. Waiting on another team is included. It assumes the coming weeks look like those eight, so a holiday or a new hire is not seen." | src/main/java/desk/Forecast.java:7, src/main/java/desk/Forecast.java:26, src/main/resources/data.sql:3 | JUnit forecastMakesAPodWaitForAnotherPod passed. Read data.sql: eight weeks per team, no other input about the future
- "Risky changes need two reviewers. Changes that post money or touch the labor audit trail need two, others need one. The person who ran the agent is refused, and so is anyone not marked senior. There is no sign-in: you pick the reviewer from a list, so the app cannot tell who is pressing the button." | src/main/java/desk/Gate.java:10, src/main/java/desk/Gate.java:28, src/main/java/desk/Desk.java:125 | Local app: the person who ran the agent was refused on CH-201, a senior who had not reviewed it was accepted. Sent a sign-off on CH-202 for a person who is not senior: refused
- "A sign-off does not clear failing tests or forbidden access. If an agent used access it was not given, the work has to be redone. The demo has no way to redo it, so such a change stays held." | src/main/java/desk/Gate.java:34, src/main/java/desk/Gate.java:36 | Sent sign-offs by a senior on CH-204 (tests failing) and CH-301 (access not given): both refused
- "The release update repeats the board. Code puts it together from the same numbers you see. It is as right as the data behind it, and the app does not send it." | src/main/java/desk/Desk.java:161 | Pressed Write release update after two moves: 91%, the three held changes and the two moved promises, as on the board. JUnit theUpdateOnlyRepeatsTheBoard passed
- "The first card reads 8%, the chance that everything in scope ships on time." | src/main/java/desk/Forecast.java:44 | Pressed Start over in the local app: 8%
- "Likely done: the week by which 85% of the trials have finished that promise." | src/main/java/desk/Forecast.java:42 | Read the line: the finish weeks are sorted and the one at 0.85 of the list is taken
- "The second reads 5 changes held." | src/main/java/desk/Desk.java:68 | Same screen: 5
- "The chance rises to 91%." | src/main/java/desk/Forecast.java:44 | Moved the two promises out in the local app: 21%, then 91%
- "6 JUnit tests cover the gate, the refusals, the dependencies and the forecast." | src/test/java/desk/DeskTest.java:27 | gradle test: 6 passed

## Not run

- The live address: this network refuses it, so the Try it steps were done on a local copy of the same code instead.
- docker build and docker run were run, and the page answered 200. The build ran with this sandbox's proxy certificate added to a scratch copy of the Dockerfile.
- The JUnit and Vitest commands were run as printed: 6 and 1 passed.

## Pictures

- docs/main.webp and docs/after.webp are pending: a later script takes them. None were made here.

## Unsure

- Nothing left in the README that could not be shown in the code or a local run.
