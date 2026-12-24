# Claims

Run on a local copy (Node 22) with a scripted Chromium using software 3D rendering.

- "On **Design**, the sample closet costs $1,862 and the page says **Fits." | shared/engine.ts:77, web/main.tsx:81 | Reset the data and read the price and the message.
- "The same picture goes from 6 draw calls to 28, over the budget of 20, and the count turns red." | web/Viewer.tsx:8, web/Viewer.tsx:94 | Unticked the box and read the counter before and after.
- "A new catalog is tried on saved designs before it goes live." | server/store.ts:119, tests/api.test.ts:20 | The first dealer's button was disabled with 1 would break. After the pin, publishing worked.
- "A pinned design keeps its old rules and price in the saved list." | server/store.ts:72, server/app.ts:59 | The pinned design stayed at $919 in the list. Opened in 3D it was quoted at $977 and marked as sagging.
- "The server refuses to save a design that breaks a rule." | server/store.ts:79, tests/api.test.ts:43 | `npm test` sends an unbuildable design straight to the server: refused.
- "Erasing removes the person and keeps the design." | server/store.ts:139, tests/api.test.ts:36 | Erased the first homeowner: the list shows erased, and the design and price are still there.
- "Equal parts are drawn together." | web/Viewer.tsx:98, web/Viewer.tsx:111 | Same counter as above. The extra call for a marked section is read from the code.
- "The dealer is picked from a list, and the Privacy screen lists homeowners of all dealers." | server/store.ts:127 | Opened Privacy: homeowners of the three dealers are listed together.
- "Visitors share the data, so do not type real names." | server/store.ts:45 | One store object serves the whole process.


## Not run

- The live address: this network refuses it, so the steps were done on a local copy.
- `docker build`: no Docker service here. The commands under Run it were run instead.

## Pictures

- `docs/main.webp` and `docs/after.webp` are linked and still to be made.

## Unsure

- Nothing.
