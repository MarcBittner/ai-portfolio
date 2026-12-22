# youth-coach-connect

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://youth-coach-connect-demo.tanglement.dev

![phone screen with a coach reply beside the staff coach queue](docs/screenshot.png)

A young person asks for a mental health coach from their phone, often on a weak signal. That request has to arrive, and arrive only once. This demo shows the phone screen, the coach's queue, and what the on-call engineer sees when a bad release stops requests getting through. All people and messages are invented.

## Try it

1. Turn on **Simulate poor signal** and press **Ask for a coach**. The phone shows **It took 2 tries and was saved once**.
2. In **Coach queue**, press **Send reply**. The reply appears on the phone.
3. Open **On-call** and press **Turn on release 2.4.0**. Turn off **Simulate poor signal**, choose **Sleep**, then press **Ask for a coach**. The phone shows **Not sent yet. Your message is kept on this phone.** On-call shows a page, the error rate and the failing line in the event log.
4. Press **Roll back to 2.3.0**, then **Send saved message** on the phone. The message is delivered and the queue holds it once.

**Reset demo** starts again.

## Why it is built this way

- The phone makes one key per message and reuses it on every retry. The server answers a repeat with the original request, so a lost reply cannot create a second one.
- A refused request (bad input) is not retried. A server or network failure is, and the message is kept if every try fails.
- The crisis number stays on the screen whatever the network does. Messages with risk wording move to the top of the queue by a fixed rule, not a model.
- The event log records request ids and errors, never what the young person wrote.

## Technical details

- TypeScript on Node.js 22. The server uses the built-in `http` module, with no framework.
- The phone screen is written with React Native components and shown in the browser through `react-native-web`. It has not been built or tested on iOS or Android.
- The staff app is React, bundled with esbuild.
- Tests (`node --test`) cover the retry and key rule, saving after repeated failure, rollback, urgent ordering, input checks and separation between visitors.
- Release 2.4.0 contains a deliberate fault so the rollback has something real to fix.
- Not included: sign-in, a database (data lives in memory and resets on restart), real alert delivery, and keeping a saved message after the page is reloaded. The risk wording rule is an illustration, not a clinical screen.

```sh
docker build -t youth-coach-connect . && docker run -p 8080:8080 youth-coach-connect
```
