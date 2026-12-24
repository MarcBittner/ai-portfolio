# Claims

Run on a local copy (Node 22) with a scripted Chromium. The picker was tried with a small local stand-in for the model that returned fixed replies.

- "The trace shows a 401, a new token pair, a 429 with a wait of 250 ms, and then success." | src/connection.ts:28, src/connection.ts:31, src/connection.ts:36 | Ran the ticket recipe with both boxes ticked and read the trace.
- "A model may choose a recipe, not write the steps." | src/pick.ts:32, src/pick.ts:34, src/recipes.ts:47 | Stand-in replies: a real id was used, "NONE" gave no recipe, "delete-everything" fell back to keywords, "NONE of bugs-to-chat" was read as bugs-to-chat.
- "An expired token is refreshed once." | src/connection.ts:30, src/connection.ts:41, tests/core.test.ts:16 | Ticked the box and ran: 401, new pair (version 2), 200. The limit is read from the code.
- "Removed access stops the agent." | src/connection.ts:39, src/app.ts:115, tests/server.test.ts:34 | Ticked the box and ran: stopped with "Ask the user to connect it again." The next run worked.
- "The agent does not see a token." | src/mcp.ts:24, src/mcp.ts:25, src/app.ts:72 | Read the tool results: they hold the reply of the app only. Ran the copied script outside the page: it worked with the address alone.
- "Four notes: three from those counts, one from requests that matched no recipe" | src/insights.ts:36 | Read the four notes, and saw the lunch request become the most requested one after three tries.


## Not run

- The live address: this network refuses it, so the steps were done on a local copy.
- `docker build`: no Docker service here. The commands under Run it were run instead.
- A real language model: none is reachable here.

## Pictures

- `docs/main.webp` and `docs/after.webp` are linked and still to be made.

## Unsure

- `package.json` names no licence. The badge follows the LICENSE file.
