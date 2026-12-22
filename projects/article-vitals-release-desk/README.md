# article-vitals-release-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://article-vitals-release-desk-demo.tanglement.dev

![article pages over budget and the releases measured against them](docs/screenshot.png)

A news site is busy with a breaking story, article pages have turned slow, and four teams shipped something that morning. This demo helps the person who leads those teams find the release that did it, undo it, check the fix before it ships again, and see which team needs help. Every reader sample, release, team and name is invented.

## Try it
1. Look at **Core Web Vitals**. **Article** pages are over budget for **Largest paint (LCP)** and **Layout shift (CLS)**.
2. Press **Measure each release**. Each release gets an **LCP change**, a **CLS change** and a **Verdict**. The cause is the 07:35 ad release, not the latest one.
3. Press **Switch off flag R2**. The pages return to budget and the time to restore is shown. Undoing any other release leaves them slow.
4. Under **Review the fix**, press **Apply requested changes**, choose a name in **Human reviewer**, then press **Approve design**.
5. In the team table, **Revenue platforms** has no one on call. Pick a name under **On call**.

## Why it is built this way
- A release is judged by the change on the pages it touched minus the change on the pages it did not. A traffic swing that moves every page is not blamed on a release.
- Speed is read at the 75th percentile, the level the Core Web Vitals thresholds are defined at. An average hides the slow readers.
- Code written with an AI assistant cannot be approved until a named person has read it and a test covers it.
- Today's failed release is added to its team's numbers, so the scorecard and the incident cannot disagree.

## Technical details
- Next.js 15 App Router, React 19 and TypeScript. The measuring, review and scorecard rules are plain functions in `lib/`.
- `GET /api/report` returns the release measurements and team numbers as JSON. `GET /health` answers the container check.
- Reader samples are generated from a fixed seed, so every visit sees the same morning. Changes live in the browser tab.
- Tests (Vitest) cover the percentile, which release is blamed, which rollback restores the pages, the approval rules and the scorecard.
- Not included: real reader monitoring, a connection to any CMS or ad service, sign-in, storage.

```sh
docker build -t article-vitals-release-desk . && docker run -p 8080:8080 article-vitals-release-desk
```
