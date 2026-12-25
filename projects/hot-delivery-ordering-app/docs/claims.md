# Claims checked for the README

- "One set of hold-time rules for app and server." | server/store.ts:31 | live demo: North Hills marked scallops too far; npm test server refusals
- "A retry does not make a second order." | server/store.ts:26 | live demo with the weak signal switch: one order
- "Vessels are closed out after a pickup time is chosen." | server/store.ts:61 | npm test; live demo refunded after choosing a time
- "One code base for web and phones." | src/screens/OrderScreen.tsx:12 | npm run build made the web bundle; phone bundles not built here
- "Looks come from tokens." | src/ui/theme.ts:5 | live demo: Wireframe restyled the screens
- "Shared data: every visitor sees and can change the same orders." | server/app.ts:32 | live demo: Dispatch listed an order this walk did not place
- "Every visitor sees and can change the same orders." | server/app.ts:32 | same
- "Seared scallops now read "Too far: 20 min short" and cannot be added." | src/domain/menu.ts:13 | live demo: North Hills showed Too far: 20 min short, hold 45 against a 65 minute trip

## Not run

- npm run build:native and npm run typecheck.

## Pictures

Pending; to be taken from the live address.

## Unsure

Nothing.
