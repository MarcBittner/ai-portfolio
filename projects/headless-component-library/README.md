# Headless component library

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://headless-component-library.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A web team builds sites for several clients, and each client keeps its texts in a different content
system. This demo uses one set of page parts for two of them. It previews a page, holds back
publishing while something is missing, and says why in words a client can act on.

**Live demo: [headless-component-library.demo.tanglement.ai](https://headless-component-library.demo.tanglement.ai)**

The product, the pages and the customer quote are invented.

![The page preview with two problems, next to the editor and the checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/headless-component-library/docs/main.webp)

## Try it

1. Press **Reset sample data**. Two problems block publishing: a picture without a description, and a button that says "Click here".
2. Under **Content source**, press the button that is not selected. The preview stays the same, while the field names in the editor change.
3. In **Image alt text**, type a short description of the picture. One problem is left.
4. Press the edit button on the `CallToAction` part, set **Button label** to `Start a free trial`, and press **Publish**.
5. Under **Preview width** press **Phone**, then tick **Long content test**. A long heading and a missing picture appear, and the checks say what to fix.

## What it does

| Part | What it does |
|---|---|
| Page preview | The page drawn from the library, at phone, tablet or desktop width |
| Checks before publish | What blocks publishing, and what is only advice |
| Edit Hero | The fields of the chosen component, with their names in the content system and the raw entry |
| Note for the client | The same problems in plain words |
| Component library | A table of the components, with a guideline, the fields and the pages that use them |

## Why it is built this way

- **Changing the content system leaves the page as it is.** An adapter for each system turns its entries into the same fields, and the components see only those. This was shown with sample entries in two formats, not with a live system.
- **One list describes the components.** The editor, the checks and the library table are built from it, so a new length limit shows up in the checks without other edits. A new field still needs a name in each adapter and a place in the component.
- **A gap blocks publishing, and a long text only warns.** A designer may accept a long heading, but a missing description leaves some visitors without the picture. The checks look for presence, not quality: "image" passes as a description, and "Click here!" with an exclamation mark passes as a button.
- **Hard content is one click away.** The switch puts in a long heading, a missing picture and a very long word, so a designer can see how the page copes. It is one fixed set of texts, and a person has to look: no tool compares pictures of the page.

![The page at phone width with the long content test on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/headless-component-library/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Entry in format one] --> X[Adapter one]
  B[Entry in format two] --> Y[Adapter two]
  X --> P[Same fields]
  Y --> P
  L[Component list] --> C[Checks]
  L --> E[Editor]
  P --> C
  P --> R[React components]
  C --> N[Verdict and client note]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15, React 19 |
| Styles | SCSS, with a container query for the preview widths |
| Server | Node 22, no database |
| Tests | Vitest |

## Run it

Needs Node 22. No database and no key. The page opens on port 8080.

```bash
npm ci
npm test
npm run build
npm start
```

## Technical details

- **Privacy:** edits stay in the browser and are gone after a reload. No sign-in.
- **Publish:** it marks the page as published on this screen only. Editing the page afterwards takes the mark away.
- **Other checks:** a page needs exactly one main heading. A page title over 60 characters and a description over 160 give advice.
- **Data:** two sample pages with seven sections, written in `lib/content.ts`.
- **Tests:** 7 tests cover both adapters, the checks, the long content and the client note.
- **Not included:** a live content system, sign-in, picture comparison, and tests with a screen reader.
