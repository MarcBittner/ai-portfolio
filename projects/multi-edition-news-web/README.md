# Multi-edition news front end

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg?branch=main)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Next.js](https://img.shields.io/badge/Next.js-15-000?logo=nextdotjs&logoColor=white)](https://nextjs.org)
[![React](https://img.shields.io/badge/React-19-61dafb?logo=react&logoColor=000)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178c6?logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![GraphQL](https://img.shields.io/badge/GraphQL-16-e10098?logo=graphql&logoColor=white)](https://graphql.org)

**Live demo: https://multi-edition-news-demo.tanglement.dev**

The Meridian Ledger is an invented publication with US, EMEA and Asia editions. A publisher like this depends on readers trusting it while one story travels to several front pages, to search engines, to social cards, to feeds and to partner APIs. This is the reader-facing front end for that job.

## Try it (about two minutes)

1. Open the US edition, then the Asia edition: each has its own lead story and local datelines, from one set of content.
2. Open the flood budgets story in the EMEA edition. It is labelled as first published in the US edition, and its canonical link points there.
3. Publish a correction from the editor's desk. The static page is rebuilt, the correction is shown to readers, and the structured data changes.
4. On the start page, run the GraphQL query. The bar at the foot of every page shows the Core Web Vitals of your visit against a budget.

The demo host sleeps when idle, so the first request can take up to a minute.

## Technical details

- Next.js App Router with React Server Components and TypeScript. Edition and article pages are statically generated and revalidated every five minutes; publishing a correction revalidates the affected paths at once.
- Search: `NewsArticle` / `OpinionNewsArticle` JSON-LD with correction comments, canonical and `hreflang` links, a news sitemap.
- Distribution: RSS per edition (`/feeds/asia`), REST (`/api/articles?edition=us`), GraphQL (`POST /api/graphql`).
- Performance: sized images with priority on the lead, lazy loading elsewhere, and a video-style explainer whose code is split out and fetched on request. Vitals come from `useReportWebVitals`.
- Accessibility: skip link, labelled controls, visible focus, status messages announced.
- Limits: content is a fixed in-code set; corrections are picked from a short list and kept in memory, so a restart clears them.

Run locally: `npm ci && npm run typecheck && npm test && npm run build && npm start`. `SITE_URL` sets the public address used in links.
