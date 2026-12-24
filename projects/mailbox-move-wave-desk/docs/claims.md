# What backs the README

Each line: the sentence, where the code or test is, and what was run.

- "It locks 89 people out of a mailbox they work in." | web/src/core/sample.test.ts:15 | `npx vitest run src/core/sample.test.ts`, and a separate count from the four sample CSV files gave 89 people and 127 split pairs
- "It locks out 44 people, not 89." | web/src/core/sample.test.ts:16 | `npx vitest run src/core/sample.test.ts`; the same 44 on the page in the container
- "The lost access-days fall from 428.1 to 68.4." | web/src/core/sample.test.ts:16 | `npx vitest run src/core/sample.test.ts`, and a separate count from the four sample CSV files gave 428.1 for the department plan
- "Every person and shared mailbox by weekend, with the access each Monday lacks" | web/src/WaveMap.tsx:118 | read the map against the sample: 118 people, 19 other mailboxes, one mark each
- "The smallest-loss group is a minimum cut, and tests compare it with every possible group on 40 small cases." | web/src/core/night.test.ts:49 | `npx vitest run src/core/night.test.ts`: 40 rounds, 256 groups each
- "It matches the best of all assignments on 40 small estates." | web/src/core/planner.test.ts:57 | `npx vitest run src/core/planner.test.ts`: 40 rounds, 2,187 assignments each, within 0.02 access-days
- "Without a usage file all access does, and the screen says so." | web/src/core/planner.test.ts:30 | the same test file; loaded two files without usage in the browser
- "Too few weekends, or a department with every weekend closed, gives the reason and a button that repairs it." | web/src/core/planner.test.ts:108 | closed all five weekends for Finance in the browser, read the reason, pressed **Add a weekend**, got a plan
