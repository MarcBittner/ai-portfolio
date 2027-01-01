# A radio's product page, for two markets

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://two-market-product-story-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![three.js](https://img.shields.io/badge/three.js-000000?logo=threedotjs&logoColor=white)](https://threejs.org/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A product page has to make you want the thing and work for everybody. This one shows a small radio on a
stone ledge at night, for readers in the United States and in Germany, on desktop and phone.

**Live demo: [two-market-product-story-demo.tanglement.dev](https://two-market-product-story-demo.tanglement.dev)**

The radio, its name, its prices and its texts are made up. Nothing is sold.

![The radio on a wet stone ledge with its name and one button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-market-product-story/docs/screenshot.png)

## Try it

1. Press **Turn it around**. The radio turns once and **Turn left**, **Turn right** and a **View angle** slider appear. Press **Turn right** twice: the line under the slider reads "Left side, 90 degrees".
2. Scroll down. You reach the dial close up, then the inside with six named parts, then the radio at home in the evening.
3. In the bar at the bottom, press **Germany**. The page stays where it is. The words turn German, the price reads "199 € inkl. MwSt." and the charger gets a German plug.
4. Press **Phone** (on a wide window), then **Motion off**. The phone layout appears at the same spot, and scenes now change without movement.
5. Press **In den Warenkorb**. A note says this is a demo and nothing is charged. **Beispiel zurücksetzen** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Four scenes | The radio, the dial, the parts apart, the evening at home |
| Turning | Drag, two buttons, or a slider that says its position in words |
| Market switch | Language, tax, price, date, decimal comma, units and plug, from one text file per market |
| Screen switch | Phone layout inside a wide window |
| Bag | Holds one radio. There is no checkout |
| Last line | How long the first picture took on your device |

## Why it is built this way

- **Scrolling stays yours.** No listener takes over the wheel or touch. Each scene is computed from the scroll position alone.
- **The first picture is the scene itself.** A still, rendered by the same code at the same camera, shows first. The 3D loads after it and draws over it. A browser test compares the two.
- **Nothing is lost without 3D.** With reduced motion, scenes hold still. Without WebGL the turn buttons step through pictures of the four sides. Without JavaScript the story stays readable in both markets, and dead switches say why.
- **Two markets are one set of facts.** A test fails when a sentence is missing in one market, or when a weight, size, time or date differs in substance. Prices differ on purpose; only their tax form is checked.
- **Text stays readable over a picture.** A checker cannot see what a canvas draws, so a test measures the pixels behind the text.

![The radio taken apart, each part named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-market-product-story/docs/detail.png)

The radio is made in code: drilled holes, a ridged dial and a sewn strap. `src/tokens.json` holds colors,
spacing, type sizes and motion times for the CSS and the 3D scene.

## Who runs it this way

- [WCAG 2.2, dragging movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html): what can be dragged must also work with single presses.
- [ARIA slider pattern](https://www.w3.org/WAI/ARIA/apg/patterns/slider/): arrow keys, Home, End and a spoken value.
- [WCAG 2.2, animation from interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html): motion started by scrolling can be switched off.
- [Web Vitals](https://web.dev/articles/vitals): largest paint within 2.5 s, layout shift at most 0.1, response to a press within 200 ms.
- [Directive 98/6/EC](https://eur-lex.europa.eu/eli/dir/1998/6/oj/eng): the selling price shown to a consumer in the EU includes VAT.

## Architecture

```mermaid
flowchart LR
  M[us.json, de.json] --> B[Vite build]
  T[tokens.json] --> B
  B --> P[Prerendered page per market]
  T --> S[three.js scene]
  S --> I[Stills, rendered once]
  I --> P
  P --> V[server.py]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, no UI framework, Vite |
| 3D | three.js |
| Type | Instrument Serif and Instrument Sans, open font license, kept in the project |
| Server | Python 3.11 standard library |
| Tests | Vitest, Playwright, axe-core |
| Container | Docker |

## Run it

Needs Node 22 and Python 3.11 or newer.

```bash
cd projects/two-market-product-story
npm ci
npx playwright install chromium
npm run build
npm test
python3 server.py
```

Open http://localhost:8080. After a scene change, run `npm run stills`, then build again.

## Technical details

- **Privacy:** no cookies, no storage, no analytics, no outside requests. The bag lives in the open tab.
- **Limits:** the speed limits are tested on a slowed phone profile with software drawing, with presses after the first turn ends. Not field data.
- **Data:** one invented product. Each market page carries one `Product` entry in JSON-LD, checked against the visible text.
- **Tests:** keyboard, scrolling, markets, fallbacks, axe, contrast, width and weight.
- **Assumptions:** US prices are shown before sales tax and German prices with VAT.
- **Left out:** a second product, colors, reviews, sound and checkout.
- **Main choice:** geometry made in code. A modeled file allows finer shapes but weighs more.
- **At ten times the size:** product facts would come from a catalog, stills would be rendered in the build, and files would sit behind a cache.
- **Legal:** no personal data is held. A real shop would add return rights, its legal notice and battery information.
