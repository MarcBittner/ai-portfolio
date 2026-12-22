# multi-edition-news-web

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://multi-edition-news-demo.tanglement.dev

![front page of an invented newspaper with US, EMEA and Asia editions](docs/screenshot.png)

A publisher with international editions sends each story to several front pages, to search engines, to feeds and to partners. When a story is corrected, all of them have to change. This is the reader-facing site that does that for a paper with US, EMEA and Asia editions. The paper, its stories and its people are invented.

## Try it
1. Press **US edition**, then **Asia edition**. The lead story differs and the datelines use the desk's time zone.
2. Go back to the home page (**The Meridian Ledger**) and open **a US story syndicated to EMEA**.
3. Choose a note under **Correction to publish** and press **Publish correction**. The story shows the correction, and the structured data below gets a new `dateModified` and a `correction` entry.
4. On the home page, open **Asia RSS feed** and **news sitemap**.
5. Press **Run query** under **Partner API: GraphQL**. You get the top two EMEA stories with their canonical links. The bar at the foot of the page shows this visit's Core Web Vitals.

Corrections are shared by all visitors and are lost on restart.

## Why it is built this way
- Story pages are built ahead of time and rebuilt when a correction is published, so readers get fast pages and corrections still show at once.
- Syndicated copies point search engines at the home edition and list the other editions, so the copies do not compete with each other.
- A correction feeds the page, the structured data and the API from one record.
- Visitors pick a correction from a fixed list, so a public page takes no free text.
- The video player is downloaded only when someone asks for it, to keep the first load small.

## Technical details
- Next.js 15, React 19 and TypeScript. Static and incremental rendering.
- Outputs: JSON-LD `NewsArticle`, share card tags, language alternates, an RSS feed per edition, a news sitemap, a REST API (`/api/articles`) and GraphQL (`/api/graphql`).
- Content is one file (`lib/content.ts`) and corrections are held in memory. There is no content management system or database.
- Tests (Vitest) cover front page order, datelines, canonical links, corrections, feeds, GraphQL and escaping of structured data.
- Not included: sign-in, search, real images and video.

```sh
docker build -t news-web . && docker run -p 8080:8080 news-web
```
