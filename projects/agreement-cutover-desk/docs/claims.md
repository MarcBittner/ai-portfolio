# What backs the README

- "The top line says buyers could spend $5,254,500 that is not there." | web/src/engine/engine.test.ts:78 | `npm test` in `web/`, and added up by hand from the sample files: 7,450,000 - 256,500 - 1,939,000
- "19 documents load and 5 are rejected." | web/src/engine/engine.test.ts:185 | `npm test` in `web/`, and the same step pressed in a browser at 1360 and 390 px
- "Press **Run the load again**: 5 load, and the 19 already there stay as they are." | web/src/engine/engine.test.ts:194 | `npm test` in `web/`, and the same step pressed in a browser at 1360 and 390 px
- "$1,939,000 is left to spend on both sides." | web/src/engine/engine.test.ts:200 | `npm test` in `web/`, and by hand: 210,000 + 375,000 + 200,000 + 0 + 490,000 + 300,000 + 144,000 + 220,000
- "The contract record loads with an amount of zero and a link to it." | web/src/engine/engine.test.ts:231 | `npm test` in `web/`
- "The gate says no-go while a question is open." | web/src/engine/engine.test.ts:235 | `npm test` in `web/`
- "A test changes one limit in a file and checks that the proof reports the difference." | web/src/engine/engine.test.ts:226 | `npm test` in `web/`
- "**Tests:** figures worked out by hand, broken input files, and 40 random sets of deals that must tie after a clean load." | web/src/engine/engine.test.ts:318 | `npm test` in `web/`
- "**Limits:** one currency per load, 2 MB per file, and one agreement per order." | web/src/engine/parse.ts:16 | a file over 2 MB pasted in a browser, refused with its name
