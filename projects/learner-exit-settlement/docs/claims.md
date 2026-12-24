# What backs the claims in the README

Tests need `DATABASE_URL`. `T` stands for `npx vitest run`.

- "The program earned $315.32, but $712.50 is spent or promised, so $397.18 is missing." | tests/plan.test.ts:35 | `T tests/plan.test.ts -t "worked example"`. By hand: 900.00 x 48 / 137 = 315.32; 210 + 145.50 + 120 + 48 + 189 = 712.50; 712.50 - 315.32 = 397.18
- "Three of five cases are settled already." | tests/engine.test.ts:21 | `T tests/engine.test.ts -t "settled three of five"`
- "In full if the learner was enrolled on a count day" | lib/plan.ts:29 | `T tests/plan.test.ts -t "by count day"`
- "An approval belongs to one version of the case. If money moves between reading and pressing the button, nothing is approved." | lib/engine.ts:54 | `T tests/engine.test.ts -t "changed since"`
- "The bank gets the same key every time." | lib/engine.ts:105 | `T tests/engine.test.ts -t "does not pay twice"`: two requests, one key, one payment number
- "A stopped worker cannot come back and write." | lib/engine.ts:92 | `T tests/engine.test.ts -t "back from the dead"`: the old worker goes on after a new one took over and is turned away
- "Each worker holds a lease of 4 seconds, and each step checks under a lock who owns the case." | lib/engine.ts:7 | `T tests/engine.test.ts -t "does not pay twice"`: a new worker is refused until the lease ends
- "A booking that does not add up to zero is refused at commit, and booked lines cannot be changed." | db/schema.sql:148 | `T tests/engine.test.ts -t "the database refuses"`
- "A gap with a purchase after the notice waits for a person, and so does a claim in review, whatever the limit." | lib/plan.ts:86 | `T tests/engine.test.ts -t "never past a possible bill"` and `T tests/engine.test.ts -t "in review"`
- "It can be removed after six hours without use, or once 200 newer visits exist." | lib/workspace.ts:69 | read in the query; 240 first visits in bursts of 60 were all answered
- "Limits: 20 own cases with 60 purchases each per visitor." | lib/workspace.ts:176 | read in `addCase` and `readCase`
- "The date of today is fixed at 12 November 2026." | lib/engine.ts:8 | read in the code
