# Claims in the README

- "You see the new SQL, a clean-up for later, and eight checks it passed." | web/src/core/rewrite.ts:181 | pressed the button; web/test/rewrite.test.ts expects eight results, all true
- "A model draft passes the same eight checks as the rules' version." | web/src/core/rewrite.ts:181 | a stand-in model sent a draft without a trigger (refused at the column comparison) and a correct one (accepted)
- "A rehearsal that takes longer than 30 seconds is stopped." | web/src/engine.ts:13 | an endless recursive query was stopped after 30 s, and the page worked again after a reset
- "Without SQL of the old release, or without the image list of the destination, the answer stays HOLD." | web/src/core/rehearse.ts:202 | web/test/plan.test.ts empties each of the two and expects HOLD
