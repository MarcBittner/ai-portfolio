# Claims

Sentences of the README, where the code backs them, and what was run.

- "10 of 19 wake-ups will go wrong, and 7 of those devices are in sync with the cloud." | src/test/groovy/ringcheck/NightFlowSpec.groovy:57 | `gradle test`; the ten rows counted by hand on the page, the seven with equal version numbers too
- "New York is open: it will ring at 07:30 instead of 06:30." | src/test/groovy/ringcheck/NightSpec.groovy:36 | `gradle test`; by hand: 06:30 at UTC-4 is 10:30Z, the device counts with UTC-5 and rings at 11:30Z, which is 07:30
- "New York is wrong again, and Send it as a new version now gives it the right offset." | src/test/groovy/ringcheck/PlannerSpec.groovy:79 | `gradle test`; the step pressed in a browser
- "Repair all" | src/test/groovy/ringcheck/NightFlowSpec.groovy:213 | `gradle test`; the button carries out the plan of each device that has one, a second press covers devices whose first repair was refused
- "Nothing is stored" | src/main/java/ringcheck/Api.java:120 | read: the call reaches no repository and logs no content; device rows compared before and after a check
- "It judges the ring, not the version number." | src/main/java/ringcheck/core/Night.java:43 | `gradle test`: seven devices in sync are flagged, two devices behind are not
- "A repair is tried before it is sent." | src/main/java/ringcheck/core/Planner.java:38 | `gradle test`: the chosen document is applied to a copy and judged again
- "A confirmation is not trusted." | src/main/java/ringcheck/shadow/ShadowService.java:232 | `gradle test`: a device that confirms and forgets ends as NOT_STORED; tried in a browser with Toronto
- "When a firmware confirms exact ring times and drops them, other devices on that firmware are offered the phone instead." | src/main/java/ringcheck/shadow/ShadowService.java:292 | `gradle test`: Halifax after Toronto
- "A message is sent only after its row is saved." | src/main/java/ringcheck/shadow/Bridge.java:62 | read, and the broker stopped during a repair: the row stayed and the message arrived after the restart
- "An unanswered document is sent again, three attempts in total." | src/main/java/ringcheck/shadow/ShadowService.java:40 | `gradle test`: one lost message gives attempt 2, three lost messages give NO_ANSWER
- "After the third attempt the phone is offered." | src/test/groovy/ringcheck/NightFlowSpec.groovy:165 | `gradle test`
- "Old news does not win." | src/main/java/ringcheck/shadow/ShadowService.java:213 | `gradle test`: five quick replugs, and two edits at once give 202 and 409
- "Exact ring times cover 72 hours." | src/main/java/ringcheck/core/Planner.java:18 | `gradle test`: the list ends on Wed 17 March at 00:00 in New York
- "20 devices, code in the same process" | src/main/java/ringcheck/shadow/Seed.java:31 | `gradle test` counts 20 rows
- "the check is started by a person, for 20:00 Pacific time and the 14 hours after it." | src/main/java/ringcheck/core/Night.java:26 | read
- "A pasted document may have 60,000 characters." | web/src/OwnCheck.tsx:42 | 70,000 characters in a browser, 60 MB to the server: both refused with a reason
