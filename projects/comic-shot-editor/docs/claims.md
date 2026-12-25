# Claims

"Attack script" means requests sent to `npm run dev`.

- "A panel is data, not a picture." | lib/model.ts:20 | read the types; the stored document holds no images
- "Shot, scene, cast and lines are stored, and one function draws them as SVG for both the editor and the reader." | lib/render.ts:83 | ran the live demo: the editor and the reader both showed drawn panels; both import renderPanel
- "A stale save is refused." | lib/store.ts:50 | attack script: a second save with the old revision got 409; live demo step 4
- "A published episode is a copy of one revision." | lib/store.ts:63 | tests/comic.test.ts: a later save did not change the episode
- "Later edits to the draft do not touch it, and publishing it again while it is still the current draft returns the same episode." | lib/store.ts:60 | attack script: publish gave 201 then 200; the same content saved again published as episode 2
- "The server rebuilds what it saves." | lib/validate.ts:28 | attack script: extra fields were dropped, shot "drone" got 400
- "It keeps known fields with allowed values, and it refuses to publish a comic with errors, such as a speaker who is not in the shot." | lib/store.ts:62 | attack script: a draft with that error saved with 200 and publishing gave 422
- "All visitors share one draft and one list of episodes, so do not write anything private." | lib/store.ts:36 | read the schema: one draft row with id 1

## Not run

Nothing left out. The five Try it steps were run on the live demo, and `npm ci`, `npm test` and `npm run dev` were run in a copy of the folder.

## Pictures

Pending: `main.webp` and `after.webp` are added later by a script.

## Unsure

Nothing.
