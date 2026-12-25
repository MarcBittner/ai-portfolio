# Claims in the README

- "The model only picks a suspect." | src/triage.ts:41 | fake gateway replying "order" then "banana": first gave cause order, second fell back to keyword rules
- "Its reply is searched for one of five words, and the first one found is used." | src/triage.ts:42 | fake gateway replying "not once, order" gave cause once
- "The evidence comes from the run." | src/server.ts:86 | triage on "A phone has the wrong time" with the "twice" complaint on the live demo: "This run does not show that fault"
- "Code looks up the check that matches the suspect in a naive run of the chosen scenario, and says whether it failed." | src/triage.ts:70 | POST /api/triage on bad-night (supported true) and on the live wrong-clock scenario (supported false)
- "Keyword rules stand in when there is no usable model reply." | src/triage.ts:47 | POST /api/triage with no address, HTTP 500, "null", HTML, wrong shape and "banana": each answered 200 with a keyword rules source
- "With no model address, the model box unticked, an HTTP error, no answer, a reply marked offline or one without those words, the rules answer, and the card says so." | src/triage.ts:60 | same run as above, plus model false and a reply marked offline; page code prints "Suspect named by" with the source
- "A disagreement is flagged." | public/index.html:95 | read the page code: a red line is added when cause and rulesCause differ (not forced on screen)
- "When the model and the keyword rules name different causes, the card asks for a person to check." | public/index.html:95 | fake gateway replying "order" for the "twice" complaint returned cause order, rulesCause once
- "The left one fails five checks and the right one passes them." | src/sim.ts:160 | POST /api/run bad-night: naive fails once, complete, order, unread, push; guarded fails none; same on the live demo

## Not run

- Try it steps were run on the live demo, except opening the step by step list on the guarded side.
- `docker` is not printed, so no container was built.
- A real model gateway was not run locally; the live demo used its own.

## Pictures

pending

## Unsure

