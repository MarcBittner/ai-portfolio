# Claims

- "**Scheduling and cancelling share one permission check.** It tests sign-in, membership and role, and for a new post the plan." | src/core.ts:82 | GraphQL calls as a viewer, an outsider and an editor; read schedulePost and cancelPost
- "The limit: cancelling looks the post up before that check, and publishing later does not check again, so a post scheduled on pro still goes out after a downgrade." | src/core.ts:210 | scheduled tiktok on pro, sent a downgrade, ran a tick: published 1
- "**A repeated billing event id is ignored.** Ids are stored, and a plan change is skipped if its timestamp is not newer than the stored one." | src/core.ts:169 | sent an event twice on the page; npm test billing cases
- "**A retry after a lost reply reuses the same key.** The simulated channel looks the key up before storing a post." | src/core.ts:195 | lost-reply post on the page, published after 2 tries; npm test
- "**A stuck post is picked up again.** A post being published carries a lease of 5 simulated minutes; when it runs out, the next worker pass claims it." | src/core.ts:225 | npm test lease case
- "**Failed sends wait longer each time.** A temporary failure on the first, second or third try waits 2, 4 or 8 minutes; on the fourth it marks the post failed. A try lost to a crash counts." | src/core.ts:241 | npm test backoff case
- "The demo is shared, so start clean." | src/server.ts:11 | one store is created per server process
- "The server refuses POST bodies over 16 KB." | src/server.ts:28 | npm test sends a 20,000 character body and gets 413
- "One clock tick request can move at most 240 minutes." | src/server.ts:79 | read the Math.min
- "A request with the header `x-quiet: 1` is checked but leaves no audit row." | src/core.ts:65 | npm test quiet read case

## Not run

- Docker image build: not run here.
- The other five guided buttons beyond their GraphQL paths: not pressed one by one.

## Pictures

Pending: main.webp and after.webp are added later by a script.

## Unsure

Nothing.
