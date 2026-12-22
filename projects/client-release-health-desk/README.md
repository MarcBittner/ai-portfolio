# client-release-health-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://client-release-health-desk-demo.tanglement.dev

![release health screen showing iOS ready, Android halted and web on hold](docs/screenshot.png)

A team that ships a live auction app on iOS, Android and web has to decide, several times a week, whether a new version should reach more people. This screen puts the signals for that decision in one place: crashes, joining a stream, placing a bid, checking out, skipped tests and old libraries. It says go, wait or stop, why, and which team owns each problem. All data is invented.

## Try it

1. Press **Reset sample data**. Android reads **Halt rollout**: bids are failing, crash-free sessions are under the floor and a required test was skipped.
2. Press **Turn off the new bid sheet flag**. Bids and crashes recover, and Android moves to **Hold** because the test is still skipped.
3. Press **Run the skipped bid flow test**. Android reads **Ready to widen**.
4. Press **Widen to 50%**. It returns to **Hold** until enough people have used the new stage. Press **Add one hour of traffic** and it is ready again.
5. Press the **Web** card, then **Ship the payment form patch**. Checkout recovers and Web reads **Ready to widen**. The **Release log** lists what you did.

## Why it is built this way

- The decision is calculated by one small set of rules from the signals, never typed in, so anyone can see why a release is stopped.
- Every finding names an owner. Crashes, checks and libraries go to the platform team; a failing flow goes to the product team that builds it.
- A new stage starts with no sessions, so a release cannot be widened twice on evidence from the earlier audience.
- The same rules answer `POST /api/gate`, so a build pipeline can ask before it widens a rollout and get the same answer the screen shows.

## Technical details

- TypeScript throughout: a React screen built with Vite, and a Node server with no runtime libraries beyond the standard one. React is bundled into the page.
- `src/core` holds the gate rules, sample releases and fixes. `server` serves the page, `GET /health`, `GET /api/releases` and `POST /api/gate`.
- Tests cover each decision, the block on widening a halted release, the sample size hold, and the API's handling of good and bad input.
- Not included: real crash or performance feeds, app store or rollout tool connections, sign-in, or saved state. Reloading the page restores the sample.

Run it:

```bash
npm ci && npm run build && npm start   # http://localhost:8080
```
