# What was run for the claims in the README

- "It breaks 2 checks and withdraws 4 sign-offs." | plan/plan_test.go:126 | TestMovingTheStartDate; counted by hand: agreements (Sep 15 + 30 days) and alignment list (Nov 15 + 30 days) fail, Timeline, Participants, Beneficiaries and Payment held before
- "Five sections now read **Confirm again**." | store/seed.go:57 | browser walk against the container: four withdrawn by the change, Evaluation already waiting
- "It knows only the 16 checks in `plan/checks.go`." | plan/checks.go:43 | counted the entries of Checks
- "A test makes 4,000 random plans and confirms that a section with the same stored answers has the same check results." | plan/plan_test.go:188 | go test ./plan
- "**Limits:** 200 rooms, the least recently used goes first." | store/store.go:26 | read the delete in Enter
- "A request is at most 64 KB." | server.go:27 | TestBadRequestsGetPlainAnswers sends a longer one
- "It is not a full Section 508 audit." | web/src/screens.test.tsx:99 | a statement of what was not done; axe ran on every screen in Chromium at 1360, 390 and 320 px with no violation
- "**History** lists the newest 500 entries." | store/store.go:29 | read maxEvents and the limit in load
- "**Restart:** the container makes a new database at each start, so visitors get the sample plans again." | web/src/text.ts:53 | saved a change, ran docker restart, read the message in Chromium with one and with two visitors
