# content-component-release-check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://content-component-release-check-demo.tanglement.dev

![release check screen with a blocked release and the affected content](docs/screenshot.png)

A team keeps one set of React components that a marketing site, an account portal and a checkout all use. Editors fill those components with content from Contentful. One small change to a component can leave a price or a banner broken on a page nobody opened before release. This demo checks every content entry against the planned changes and says whether it is safe to ship, which pages would break, and what the next version number must be. All content is invented.

## Try it

1. Press **Reset sample data**. The release is **Blocked: do not release**, version **2.4.0 → 3.0.0 (major)**, and the **After release** column names three broken entries.
2. Press **Portal welcome hero** in the **Entry** column. Under **After release (3.0.0)** the preview says **imageAlt is now required and this entry has none**.
3. Tick **Add adapter: Keep reading the old price field and pass it to monthlyPrice** and **Add adapter: Use the heading when an entry has no imageAlt**. The verdict turns to **Safe to release**, **2.5.0 (minor)**.
4. Press **Two months free banner**, then tick **Remove the Notice tone promo**. The release is blocked again.
5. In **Edit entry**, change **tone (required)** to **info**. It is safe once more, but stays **3.0.0** because the component still dropped a value.

## Why it is built this way

- **The check runs the same mapping as the preview.** One function turns an entry into component props, so the table cannot say "Renders" while the preview shows something else.
- **An adapter lowers a major to a minor.** Old content keeps working, so consumers can upgrade without editing content first. The release notes mark the old field as deprecated.
- **Content is checked, not only types.** A type check passes when a prop becomes required in code. It cannot see that one published entry has that field empty.

## Technical details

- Next.js App Router, React 19, TypeScript. The page is rendered on the server per request.
- `lib/content.ts` holds content types and entries in the shape of Contentful's Content Delivery API. `components/library.tsx` is the shared component library. `lib/release.ts` maps entries to props, checks them and picks the version.
- `POST /api/release` takes `{"changes": [...], "adapters": [...]}` and returns the same verdict for use in a pipeline. `GET /health` reports status.
- Tests cover the version rules, each breaking change, the adapters, editor mistakes, server rendering of every entry and the API's refusal of unknown input.
- Not included: a connection to a real Contentful space, Storybook, visual regression tests and package publishing. Edits live in the browser and reset on reload.

Run it: `docker build -t release-check . && docker run -p 8080:8080 release-check`
