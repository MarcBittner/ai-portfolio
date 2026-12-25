# A news site with US, EMEA and Asia editions

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-edition-news-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

A publisher with international editions sends one story to several front pages, to search
engines, to feeds and to partners. When the story is corrected, readers and partners need to
see it. This is the reader-facing site for such a paper.

**Live demo: [multi-edition-news-demo.tanglement.dev](https://multi-edition-news-demo.tanglement.dev)**

The paper, its stories and its people are invented.

![A story with its correction desk and what each platform receives](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-edition-news-web/docs/main.webp)

## Try it

1. Press **US edition**, then **Asia edition**. The lead story differs, and each dateline is written in that desk's time zone.
2. Press **The Meridian Ledger** to go home, then **a US story syndicated to EMEA**.
3. Under **Correction to publish**, choose a sentence and press **Publish correction**. The story lists the correction, and the structured data below gets a new `dateModified` and a `correction` entry.
4. Press **Play the animated explainer**. The player loads only now.
5. Go home again and press **Run query**. You get the top two EMEA stories with their canonical links. The bar at the foot shows this visit's Core Web Vitals.

Other visitors share the corrections, so you may see some already there.

## Screens

| Screen | What it does |
|---|---|
| One newsroom, three editions | Home page: the three desks, links into the demo and a GraphQL box |
| US edition | The front page in that edition's own order. EMEA and Asia have their own |
| Publish correction | The editor's desk on each story page |
| Asia RSS feed | One feed per edition |
| news sitemap | Each story once, at its home edition |
| REST API | Stories of one edition as JSON |

## Why it is built this way

- **Story pages are built ahead of time.** Publishing a correction marks that story's page in each edition to be rebuilt on its next visit. The front pages do not show corrections.
- **A copy points search engines home.** A story syndicated to another edition names its home edition as canonical and lists the editions that carry it as language alternates, so search engines are asked to index one copy.
- **One record feeds the correction outputs.** The story page, its structured data and both APIs take corrections from one list, though a page built earlier can lag behind it after a restart. The RSS feeds and the news sitemap leave corrections out.
- **The correction is picked, not typed.** The server takes the story's id and the number of a listed sentence, not text of your own. There is no sign-in, so anyone can publish one.

![The front page of one edition](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-edition-news-web/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  R[Reader] --> P[Next.js pages]
  D[Editor's desk] --> C[Corrections route]
  C --> M[(Corrections in memory)]
  C -->|rebuild story pages| P
  S[content.ts stories] --> P
  M --> P
  M --> A[REST and GraphQL]
  S --> A
  S --> F[RSS and news sitemap]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15 (App Router), React 19 |
| APIs | A REST route and `graphql` with a small schema |
| Data | Stories in one file, `lib/content.ts`; corrections in memory |
| Tests | Vitest |

## Run it

Needs Node. The container image uses Node 22.

```bash
cd projects/multi-edition-news-web
npm ci
npm test
npm run build
npm start   # http://localhost:3000
```

Next.js prints a warning about the standalone setting when started this way. The site still answers. Set `SITE_URL` for both the build and the start to change the address written into links.

## Technical details

- **Outputs:** JSON-LD `NewsArticle` (`OpinionNewsArticle` for opinion), share card tags, language alternates, an RSS feed per edition, a news sitemap, `/api/articles` and `/api/graphql`.
- **Labels:** opinion and analysis stories carry a notice saying so.
- **Corrections:** at most three are kept per story, the newest ones. The list is held in memory and does not survive a restart.
- **GraphQL:** a query over 2000 characters is turned away.
- **Web Vitals:** shown in the page for this visit only, against fixed limits.
- **Video:** the explainer is a small animated drawing with a Play and Pause button, loaded on request. There is no real video.
- **Tests:** front page order, datelines, canonical links, corrections, feeds, GraphQL and escaping of the structured data.
- **Not included:** a content management system, a database, sign-in, search and real photographs.
