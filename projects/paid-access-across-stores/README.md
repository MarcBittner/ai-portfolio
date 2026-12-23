# paid-access-across-stores

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://paid-access-across-stores-demo.tanglement.dev

![customer access screen](docs/screenshot.png)

A company sells tap cards with a digital profile. People pay for the premium plan in an app store, on the web, in the online shop or through an employer. When each app checks only its own store, a paying customer finds features locked. This demo gives every screen the same answer and checks a billing rule change before it ships. All customers and dates are invented.

## Try it

1. Open the page. Customer **C-101** bought on iPhone. In **What each screen shows**, the web dashboard reads **FREE wrong** before and **PRO** after.
2. Choose **C-103** in **Customer**. They were refunded, but an older renewal notice arrived afterwards. The old web check still says **PRO**. The shared answer is **FREE**.
3. Press **Deliver in reverse**, then **Deliver twice**. The shared answer stays **FREE**.
4. Press **Release check**, set **Days of access during a card retry** to **0** and press **Run release check**. The result says to hold the release and lists who would lose access.
5. Set the days back to **16** and press **Run release check** again. It is safe to release.

## Why it is built this way

- One TypeScript file decides access. The server and the app screen import it, so they cannot drift apart.
- Messages are replayed in the order things happened, and repeats are dropped. Stores resend and reorder them.
- A rule change is run against every customer first. Any loss of paid access holds the release.
- The app screen uses React Native components, shown here in the browser through react-native-web, so the same component can go into an iOS or Android app.

## Technical details

- TypeScript throughout. A Node HTTP server, React 18, React Native components through react-native-web, built with Vite and esbuild.
- `src/shared` holds the access rules, the release check and the sample data. `src/server` is the JSON API. `src/web` is the dashboard and the app screen.
- Tests (Vitest) cover each sample case, duplicate and reordered delivery for every customer, the release check and the API.
- Not included: real store webhooks and signature checks, a database, sign-in, native iOS or Android builds.

```sh
npm ci && npm run build && npm start   # http://localhost:8080
```
