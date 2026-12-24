# Claims in the README and what was run

Runs in the container had one CPU and 256 or 512 MB. Times differ a little from run to run.

- "It counts 41 of 60 sensors at 5 customers." | internal/gate/words.go:379 | counted by hand with a separate script: 41 access keys with "delete" in the plan, joined with the 60 rows of plans/fleet.csv, give 41 sensors at 5 customers
- "The sensors get 401, and an alert fires within about 15 seconds." | rules/alerts.yml:17 | six runs in the container: first alert after 11.7 to 13.4 s
- "Within about a minute the Evidence ledger shows which records came late, and which seconds of the sensor mesa-04 are lost." | internal/control/control.go:942 | the same runs, with the gateway stopped for 20 s: settled about 32 s after the codes; one run by hand: 15 + 15 + 11 records = 41 lost
- "After about 30 seconds press Remove old keys. It is refused because of quill-03 and tern-05. Press Give it the key by hand and Wake it, wait about 12 seconds, and press Remove old keys again. It is accepted, and the ledger shows no gap." | internal/removal/removal.go:28 | five runs in the browser with these waits; test/e2e_test.go TestSafeOrder
- "It shows when each of the 41 old keys was last used." | internal/control/record.go:71 | TestSafeOrder counts 41 proofs and compares both times in each
- "Check your own plan checks your file in the browser tab and does not upload it." | web/src/check.ts:34 | web/src/check.test.ts traps the ways out of the tab; in the browser no request with a body was sent while plans were checked
- "The second apply passes when the listed sensors that held the key have sent with the new one, and the old one was unused for longer than the longest check-in." | internal/removal/removal.go:28 | internal/removal/removal_test.go, with the exact limit, a sensor that went back, one that went silent and an unknown interval
- "If neither knows a user, the tool asks a person to confirm and ends with 3, not 0. It does the same when the fleet list names no access key, user or certificate of the plan, because then it is probably the wrong list." | internal/gate/gate.go:302 | broken first: a fleet list with other key ids let the rename plan pass with 0. TestAFleetListThatDoesNotFitThePlanIsNotAPass failed, then the rule was added
- "The limit: the tool has rules for 17 resource types." | internal/gate/kinds.go:45 | counted in the table; TestATypeWithoutARuleIsNotCalledHarmless
- "A wrong clock or a record sent twice does not change the result." | internal/ledger/ledger.go:188 | TestClockErrorDoesNotMakeAGap, TestLedgerEqualsTheSendersTruth with random loss, repeats and disorder
- "The command line, the page and the live fleet run the same Go code." | internal/gate/run.go:10 | TestPageAndCommandGiveTheSameAnswer compares the bytes for the six sample plans; the live fleet calls gate.Check in internal/control/control.go:594
- "One container runs four processes in about 130 MB." | internal/control/view.go:167 | resident memory after both runs: 28 + 15 + 62 + 19 = 124 MB
- "It exits with 0 for pass, 2 for refused, 3 for \"a person has to confirm\" and 1 for a file it cannot read." | cmd/keygate/main.go:74 | run with the sample plans, a list that does not fit, `{}`, an empty file, a state file, text and a missing file
- "After four minutes without a click it goes back to healthy by itself." | internal/control/control.go:870 | TestTheFleetComesBackByItself, with the time set to 6 s
- "The better end state is no long-lived key at all" | README.md | advice, not a property of the code
- "most of them check in every 6 to 12 seconds to keep a run short" | internal/roster/roster.go:63 | 6 + n % 7 seconds; the exception is tern-05 with about 4 minutes
- "No AWS account and no cluster are used." | internal/gateway/iam.go:61 | the calls go to the gateway on the loopback address
