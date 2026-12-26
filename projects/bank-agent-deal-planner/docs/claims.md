# Claims in the README

- "The regions ask for 88 hours, you have 12 a week." | web/src/App.tsx:121 | by hand: 16 + 12 + 10 + 8 + 6 + 8 + 6 + 12 + 6 + 4
- "The plan adds $275,000 a year." | web/src/io.test.ts:13 | by hand: 124,000 + 72,000 + 65,000 + 14,000
- "Serving the biggest deal first adds $138,000." | web/src/engine.ts:175 | by hand: dispute chat 124,000 + review meetings 14,000, the other chosen deals are blocked
- "The deal enters the plan, the plan now adds $463,333, and a yellow line names the deal it pushed out." | web/src/engine.ts:127 | pressed in Chromium; by hand 1,900,000 x 20% x 2/3 = 253,333 + 124,000 + 72,000 + 14,000
- ""What would get it into the plan" says 3 more hours a week would do." | web/src/engine.ts:192 | pressed in Chromium; by hand 6 + 16 + 8 = 30 hours are due by week 2, so 15 a week
- "Seven checks look for things such as an AI voice calling out without consent in the US, or a payment approved by a text code alone in the UK and EU." | web/src/engine.ts:45 | counted: ai_call, marketing, card, sca, disclose, alone, reach; each has a test in engine.test.ts
- "A test compares it with trying each combination of eight deals." | web/src/engine.test.ts:29 | npm test, 60 random lists
- "A wording with a number that is not in the facts, or with a word such as "compliant" that the facts do not use, is thrown away." | src/dealplan/reply.py:51 | pytest; "fifteen" and "a million" passed before the word list was extended
