# Claims and what was run to check them

- "Open **Rate of pay test for hourly**. All 5 of its tests pass, yet it is on **Hold**: 57 of 196 people change, and 7 would be told their offer is affordable when it fails the test." | web/src/core/gate.ts:120 | built the container, opened the page in Chromium and read the verdict; 7 also follows from web/src/core/gate.test.ts
- "Press **Edit code**, replace `(40 * 52) / 12` with `130`, and press **Replay**. The verdict turns to **Ship**, the kept test passes, and 50 people still change as described." | web/src/core/gate.ts:176 | walked the same steps in Chromium at 1360 and 390 px
- "Four sample changes, each with its verdict: Ship, Hold, Not proven or Does not run" | web/src/core/changes.ts:30 | counted the four entries; produced each verdict in Chromium or in gate.test.ts
- "One square for each person, by employer class (the first 600, rule breaks first), plus edge cases" | web/src/PeopleMap.tsx:12 | replayed a pasted census of 5,000 people in Chromium
- "Your own people: edit, paste or open a CSV of up to 5,000" | web/src/core/census.ts:9 | pasted 5,000 rows in Chromium; census.test.ts
- "**Privacy:** the census and your edits stay in the browser and are gone after a reload." | web/src/App.tsx:42 | reloaded after editing the census; read every fetch in web/src
- "The server stores none of it and asks the model at most 12 times a minute." | src/rulegate/repair.py:13 | pytest test_calls_are_limited_and_come_back; read src/rulegate for writes
- "each replay gets a new worker and is stopped after 4 seconds." | web/src/core/run.ts:4 | replayed an endless loop in Chromium; flow.test.ts
- "**Figures:** contribution 9.02, 9.96 and 10.22 percent for 2025 to 2027." | web/src/core/rulebook.ts:11 | compared with published figures found by web search; 2027 from secondary sources only
- "**Money at risk** is an upper limit, for employers with 50 or more full-time staff, if each person claims a tax credit." | web/src/core/rulebook.ts:11 | by hand: 2 people at $5,010 and 5 at $5,670 give $38,370
- "**Rules checked:** both safe harbor tests, the 3 to 1 age limit, same terms within a class, the amount in the notice, payroll tax treatment for on-Exchange plans, and the split between employer and payroll." | web/src/core/rulebook.ts:47 | rulebook.test.ts
- "An affordable answer may not be taken away while a safe harbor still passes." | web/src/core/rulebook.ts:47 | gate.test.ts and rulebook.test.ts, written to fail first
