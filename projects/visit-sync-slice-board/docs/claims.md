# Claims in the README and what was run

The live address was out of reach of the network used here, so "local" means the app built from this folder and driven in Chromium. It used a local PostgreSQL 16.

- "The target locks at release. A later request to change it is refused, so the bar cannot move once results are in. The limit: before release you can set a target from 0 to 100, even one that is easy to meet." | src/rules.ts:270 | local: a target change after release gave 409 target_locked. Broken on purpose: the target set to 90 before release let the 10% pilot roll out, the stated limit
- "Results come from the messages, not from a status field. The server replays the site messages on each read and compares both calendars. The limit: the messages are generated, and the result of the fourth slice is a fixed 1 of 4." | src/rules.ts:167 | local: the values on the page changed with each release. Read: rows come from project(events, slices), and writeback returns 1
- "The newer version wins, not the later arrival. After the change, a delayed old message no longer undoes a newer one. The limit: this trusts the version number the site sends." | src/rules.ts:136 | sampleEvents with 300 seeds: version order left a wrong day in 0 feeds, arrival order in 300. A fully reversed feed also gave 0 with version order
- "The pilot comes first. A slice needs its done checks, then the pilot site, then a met target before it reaches the other sites. The limit: people tick the done checks by hand, and the app does not test them." | src/rules.ts:278 | local: release with an open check, roll out before the pilot, and roll out at 10% were each refused
- "An idea can stop before it is built. The fourth slice is still a question, and stopping it needs a written reason. The limit: a slice that is already released cannot be stopped in this demo." | src/rules.ts:301 | local: Stop without a reason gave Write one line saying why. A stop on a released slice gave 409 released
- "Today 35% of listed visits show the wrong day, and the target is 2% or less." | src/rules.ts:175 | local after the reset: read on the page
- "The pilot now shows 10%, so Roll out to all sites is refused too." | src/rules.ts:284 | local: 10% at the pilot, then The pilot misses its target.
- "The pilot drops to 0%." | src/rules.ts:136 | local: read on the page after the change
- "Press Roll out to all sites, and the total of visits on the wrong day or cancelled goes from 46 to 0." | src/http.ts:19 | local: 46 after the change to the pilot, 0 after the roll out
- "The sample has 255 messages, 15 of them repeats." | src/http.ts:17 | local: read in the totals
- "Concurrent clicks: each change runs in a transaction behind one PostgreSQL lock, so two visitors cannot overwrite each other halfway." | src/http.ts:32 | read: begin, pg_advisory_xact_lock(1), load, update, commit
- "`node:test`, 6 tests: 4 against the HTTP API, 2 on the rules" | test/api.test.ts:26 | npm test with DATABASE_URL: tests 6, pass 6

## Not run

- The live address. The steps were walked locally.
- The Dockerfile, which starts its own PostgreSQL 15: no Docker daemon here.
- Two visitors clicking at the same moment. The lock was read, not raced.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

- No sentence is left open.
