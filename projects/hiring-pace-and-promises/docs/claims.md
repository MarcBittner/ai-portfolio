# Claims in the README

- "The plan now reaches 60 people with the four dates kept." | web/src/engine/sample.test.ts:23 | npm test, and the walk in a browser
- "The 60 becomes 65, and that work ends two weeks late." | web/src/engine/sample.test.ts:46 | pressed the button in a browser: 60 became 65, ends Aug 13, 2027 for a due date of Jul 30, 2027
- "A pair in San Juan and Anchorage loses an hour in November." | web/src/engine/engine.test.ts:33 | npm test: 4 hours on Nov 1, 2027 and 3 on Nov 8, 2027
- "On 12 small random teams it got as many people in by the target date as a search of each combination." | web/src/engine/planner.property.test.ts:83 | npm test, seeds 100 to 111
- "A new start counts as a cost first." | web/src/engine/engine.test.ts:43 | hand case: 14 engineer-weeks end a week later with a new start, 30 end a week sooner
- "Signed offers stay put." | web/src/engine/engine.test.ts:136 | npm test, also on the random teams
- "In a browser with 4 cores the sample's three cards took about 1 second and the suggestions 3." | web/src/solver.ts:12 | timed in Chromium against the container, Dec 26, 2026
- "With 120 starts in five teams it was 10 seconds and 69." | web/src/engine/csv.ts:5 | the same, with 5 teams of 12 senior engineers and 24 starts
