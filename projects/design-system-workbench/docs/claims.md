# Claims

- "On the third tab, four contrast checks now fail, each with its measured ratio." | src/audit.ts:25 | Chromium on the live address after off-brand: muted 2.54, button 2.14, danger 2.77, border 1.24, "4 failing"
- "On the third tab all checks pass, seven changes are listed and the suggested bump is \"minor\"." | src/tokens.ts:53 | pressed dark on the live address: 7 changes, minor
- "The page shows \"tokens minor release queued with 7 change(s)\"." | src/App.tsx:167 | pressed Publish theme on the live address
- "Contrast is measured, not judged by eye." | src/audit.ts:22 | read ratios on the live address for light, dark and off-brand
- "Five colour pairs are scored with the WCAG contrast formula." | src/audit.ts:24 | counted the pairs in code and on screen
- "On the light theme, a white brand colour with dark button text passes, although the button fill then matches the page." | src/audit.ts:26 | ran runAudit on light with brand #ffffff and brandInk #111827: canPublish true
- "A failing check disables publishing." | src/App.tsx:167 | live address: disabled with 1 failing and with 4 failing
- "The button also stays disabled when no token differs from the light theme." | src/App.tsx:167 | live address: all checks pass on light, disabled
- "It shows a message and saves nothing." | src/App.tsx:167 | read the click handler; it sets one string
- "Themes are values, not code." | src/tokens.ts:38 | pressed off-brand and dark on the live address
- "Limit: the badge stays fully round whatever the radius, and placeholder text keeps its default grey." | src/ui.tsx:28 | read the class list, rounded-full
- "The version bump comes from the change." | src/tokens.ts:53 | live: none, major, minor seen; `npm test` covers patch
- "Limit: the comparison is with the built-in light theme, even after you press publish." | src/App.tsx:33 | published dark, list still showed 7 changes

## Not run

- `npm install`, typecheck, test (8 passed) and build were run; `npm run dev` was started for a few seconds only. The live bundle had the same checksum as the local build.
- The Docker image was not built.

## Pictures

Pending. main.webp: first tab. after.webp: third tab after off-brand.

## Unsure

Nothing.
