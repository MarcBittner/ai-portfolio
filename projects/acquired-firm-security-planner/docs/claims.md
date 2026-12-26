# Claims in the README

- "Worked in the order the deals closed, 4 of 6 firms go through busy season below the security floor, with 28,400 client files." | web/src/engine.test.ts:107 | 2,100 + 14,600 + 3,400 + 8,300 = 28,400; test and the page in Chromium
- "One firm stays below, with 8,300 files." | web/src/engine.test.ts:109 | all 720 orders tried; Quarrystone closes in its own season
- "Now 22,900 files are below the floor." | web/src/engine.test.ts:121 | 8,300 + 14,600; pressed in Chromium
- "The advice changes: it gives up the smallest firm and saves the largest, which leaves 10,400 files." | web/src/engine.test.ts:124 | 8,300 + 2,100; pressed in Chromium
- "The small firm is safe again, for $10,560." | web/src/words.ts:45 | 16 hours x 4 weeks x $165 = 10,560; pressed in Chromium
- "Six firms make 720 orders." | web/src/engine.test.ts:111 | 6 x 5 x 4 x 3 x 2 = 720, counted by the search
