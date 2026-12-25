# Claims in the README

- "Each property of a block merges on its own." | src/doc.ts:28 | npm test: edits to different fields both survive
- "Limit: width and depth are one property, so changing one of each collides." | src/doc.ts:5 | read the Fields type
- "A collision is listed with both values." | web/replica.ts:74 | local and live Try it step 3
- "A fixed rule picks a winner when an edit collides with one it had not seen, and the list offers the other value." | src/doc.ts:23 | npm test; live step 3
- "Limit: a later edit can clear the entry, one set-aside value is listed for a property, and edits not yet sent can be lost when a connection fails." | web/replica.ts:47 | second reader reproduced each case
- "Restoring a version makes new edits." | src/doc.ts:90 | npm test; live step 5
- "Limit: the restoring copy deletes the later blocks it knows about, a very large restore is lost, and versions live in the server's memory." | src/doc.ts:102 | read restoreOps; second reader ran both cases
- "Overlaps are found with a grid." | src/spatial.ts:18 | live Large project check: same answer yes
- "The grid compares blocks that share a cell." | src/spatial.ts:31 | npm test: grid equals brute force
- "Limits: a room takes up to 12 connections, and its edit log holds 4000 entries, the opening scheme included." | src/server.ts:12 | second reader: 13th connection refused
- "It keeps up to 20 versions." | src/server.ts:75 | read the save branch

## Not run

- The Try it steps were run locally and on the live demo. `npm ci`, type check, tests, build and start were run locally. The Dockerfile was not run.

## Pictures

pending

## Unsure
