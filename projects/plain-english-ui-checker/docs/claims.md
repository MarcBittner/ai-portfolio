# Claims

- "Code decides pass or fail." | src/agent.ts:80 | read doAssert; ran goal `check that the total is "zzz"` in the local app: check FAILED with "page shows no such line"
- "The goal reader turns a check into an expected text, and code looks for it in one line of page text." | src/agent.ts:80 | read; npm test 23/23
- "A model only picks a number." | src/llm.ts:28 | read parsePick; test "model answer is validated against the element list and role" passed
- "Saved selectors are checked before use." | src/agent.ts:159 | pressed buttons 1 to 4 in the local app: repairs logged on the renamed and menu pages
- "The test browser is pointed at the sample shop." | src/browser.ts:30 | npm test "the browser cannot leave the bundled shop" passed (fetch of an outside address blocked)
- "The counters show zero page reads and zero decisions." | src/agent.ts:150 | button 2 in the local app: page reads 0, decisions 0
- "Runs your goal on one of 4 versions of the shop, with pause, step and resume" | src/types.ts:2 | Pause showed paused at 1 step, Step moved to 2, Resume finished
- "Runs 3 sample goals on the 4 page versions, plus a wrong-total goal on each" | src/eval.ts:36 | Run the eval in the local app and npm run eval
- "A tie between the two best fails the step." | src/match.ts:74 | test "ambiguity is reported, not guessed" passed
- "The gate also requires each wrong-total run to fail." | src/eval.ts:51 | npm run eval: controls 4/4, gate PASS
- "each click or fill waits at most 2500 ms, so a very slow machine can fail a step that normally passes" | src/agent.ts:59 | one eval run at load 50 gave cold 11/12 and gate FAIL; a second gave 12/12
- "The server keeps the last 30 runs in memory." | src/server.ts:59 | read
- "The plan cache is shared by all visitors of one server, so they can see each other's goal text and clear it." | src/server.ts:110 | read /api/cache and /api/cache/reset, neither has a check

## Not run
- Try it on the live address: the run button was tried there, but the run became "unknown run" within about 5 seconds, twice. All steps were run on a local copy.
- `npx playwright install chromium`: a Chromium was already installed.
- `npm start` as printed: the server was started with `node dist/src/server.js` on another port.
- The model gateway choice: no gateway on this machine.

## Pictures
pending

## Unsure
- none
