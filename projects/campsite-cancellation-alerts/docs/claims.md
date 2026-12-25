# Claims checked

- "One screen component serves the phone app and the web preview." | mobile/App.tsx:3 | read both imports; `npm run bundle` in mobile built iOS and Android
- "A match needs one site free for the whole stay." | shared/domain.ts:85 | `npm test` (9 passed); Try it steps 4 and 5: no message after one night, a message after two
- "An offer marks its nights as booked." | shared/domain.ts:88 | `npm test` "serves campers in the order they asked"; app showed "Site A1 held for you"
- "A request sent twice makes one alert." | shared/domain.ts:66 | POST /api/sync with the same request twice and a second id for the same stay made one alert
- "A night is a calendar date, not a moment." | shared/domain.ts:52 | `npm test` date display in two time zones
- "Press **Alert me** beside "Cedar Hollow" on the website side. The row reads **Alert set**, and the phone preview lists it under **My alerts** as **Waiting for a cancellation**." | shared/AlertsScreen.tsx:91 | Chromium walk, local and live
- "Press **A camper cancels one night**. The log says one of two nights is open and no message was sent." | shared/domain.ts:111 | Chromium walk: "1 of 2 night(s) open, no message yet."
- "Switch **Offline** off. The website then shows **Alert set** for "Granite Bench"." | components/Workbench.tsx:91 | Chromium walk, local and live
- "The phone's own list can lag until its next update." | shared/AlertsScreen.tsx:35 | live walk: after step 3 the phone still read "Up to date" without the Granite Bench alert, which the website showed

- "The first three commands run the website on port 3000." | package.json:7 | `npm run dev` in a copy printed Local: http://localhost:3000
## Not run
- `npx expo start` on a phone or simulator: none in this session. `npm ci`, typecheck and `npm run bundle` were run in mobile.
- The Dockerfile: no Docker daemon.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp later.

## Unsure
None.
