# manga-reader-app-handoff

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://manga-reader-app-handoff-demo.tanglement.dev

![reader, phone hand-over and release table](docs/screenshot.png)

A reader is on page 3 of a manga on a laptop and picks up a phone. The phone app is built by a partner team, and many people run old versions of it. This demo shows where each reader lands, what they see when the partner's service misbehaves, and which features are safe to release. The manga, the apps and all numbers are invented.

## Try it

1. Under **Read on the web**, press **← Next page**. Page 4 appears, and **Continue on phone** now says page 4.
2. Set **Phone app** to **iOS 4.1**. It now opens at **page 1** in English, with the reason, and the link has no page in it.
3. Set **Partner API** to **Renamed a field**. The reader shows which field is wrong instead of a half-drawn page. Try **Down**, then set it back to **Healthy**.
4. Under **What can the squad ship?**, read the table at **80% on each platform**: **2 of 4** are ready, and each blocked row has an owner and a next step.
5. Set **Readers who must be covered** to **60% on each platform**. **3 of 4** are ready.

## Why it is built this way

- The web side does not own the apps or their API. It checks every response against the agreed shape and names what differs.
- The link carries only what that app version understands. An old version gets a plain link, not a parameter it would ignore.
- A newer place saved on the phone is never overwritten by the web.
- The release table is calculated from the same list of app versions as the hand-over, so the two cannot disagree.

## Technical details

- TypeScript, React 19, built with Vite. A small Node 22 server with no framework serves the page and a stand-in partner API.
- The rules are plain functions in `src/core`: response check, link resolver, release plan. The screens only draw their results.
- Reading order is right to left: the next button is on the left and the left arrow key moves forward. Panels have text descriptions, and English and Spanish lettering.
- Tests (Vitest) cover the response check, the link rules, the release plan and the server. CI also typechecks and builds.
- Not included: native iOS or Android code, sign-in, stored reading positions, real artwork.

```sh
docker build -t manga-reader-app-handoff . && docker run -p 8080:8080 manga-reader-app-handoff
```
