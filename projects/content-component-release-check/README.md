# Content component release check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://content-component-release-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A web team changes a shared page component, and a page that editors filled in months ago breaks.
This app checks the planned change against the content that is live and says which pages would
break, why, and which version number the release should get.

**Live demo: [content-component-release-check-demo.tanglement.dev](https://content-component-release-check-demo.tanglement.dev)**

The library, the pages and the content are invented.

![A blocked release, with the entries that would break and the reason for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/content-component-release-check/docs/main.webp)

## Try it

1. Press **Reset sample data**. The release has two changes and is blocked: 3 entries would break.
2. Under **Live content**, press **Portal welcome hero**. Its picture has no description, and the new release requires one.
3. Tick the adapter `Keep reading the old price field and pass it to monthlyPrice`, then the adapter `Use the heading when an entry has no imageAlt`. The release is now safe, as 2.5.0.
4. Tick **Remove the Notice tone promo**. One entry still uses that tone, so the release is blocked again.
5. Press **Two months free banner** and set its **tone** to `info`. The release is safe again, now as 3.0.0.

## What it does

| Part | What it does |
|---|---|
| Changes in this release | Five possible changes to the library, three of them with an adapter that keeps old content working |
| Blocked: do not release | The verdict, the next version number, and the parts of the site that would break |
| Release notes | A line for each chosen change: breaking, deprecated, added or fixed |
| Live content | The six entries, where each is shown, and what happens to it |
| Edit entry | Changes the content of an entry, and the verdict follows |
| After release | The chosen entry drawn as it is today and as the new release would draw it |

## Why it is built this way

- **The table and the preview use the same rule.** `mapEntry` turns an entry into what the component will receive, and both read its answer. It looks at fields, not at the drawn page, so a layout or color fault gets past it.
- **An adapter turns a breaking change into a minor one.** Old content keeps working and the release notes mark the old way as deprecated. It needs something to work from: clear the heading of the portal entry and the picture adapter has no text to use, so the release is blocked again.
- **Content can be the fix too.** Editing an entry reruns the check at once. The edit lives in the browser tab and is gone after a reload.
- **A build pipeline can ask the same question.** A `POST` to `/api/release` runs the same check and answers with the verdict, and an unknown change is refused. It checks the sample entries on the server, not the edits made in a browser.

![The release with the Notice tone removed as well, with four entries that would break](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/content-component-release-check/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> M[mapEntry]
  A["POST /api/release"] --> M
  L[Release changes and adapters] --> M
  E[Live content entries] --> M
  M --> V[Verdict and version]
  M --> R[Preview of the component]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15, React 19 |
| Server | Node 22, no database |
| Content | Entries in the shape of a headless content system, held in `lib/content.ts` |
| Tests | Vitest |

## Run it

Needs Node 22. No database and no key. The page opens on port 3000.

```bash
npm ci
npm test
npm run dev
```

## Technical details

- **Privacy:** nothing a visitor types leaves the browser. The page has no sign-in and stores nothing.
- **Data:** six entries of three content types, shown on three parts of a site. They are written in the code, and no live content system is connected.
- **Version rule:** the biggest change wins: breaking gives a major number, an addition a minor, a fix a patch. A breaking change with its adapter counts as minor.
- **Limits:** it knows the five changes in the list. A new kind of change needs a new rule in `lib/release.ts`.
- **Tests:** 9 tests cover the verdicts, the adapters, the version numbers, the drawn components and the API.
- **Not included:** reading real content, publishing a package, or comparing pictures of pages.
