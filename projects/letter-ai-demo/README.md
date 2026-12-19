# Revenue Floor (letter-ai-demo): a seller workspace front end

A working front end for the kind of app a sales-enablement company ships: coach a deal, practise the hard call, find the right content. React 18, Redux Toolkit (RTK Query), Material UI 6 and strict TypeScript over a small FastAPI service that streams answers. All data is synthetic: ten invented deals with call quotes, three buyer personas, 3,000 library assets.

**Live:** https://letter-ai-demo.demo.tanglement.ai

Independent portfolio demo built for Letter AI; not affiliated with Letter AI and not their product.

## Try this (about 3 minutes)

The guided walk on the left (behind the Walk button on a phone) keeps your place.

1. **Deals.** Open Northgate Freight, scored 27 of 100. The right column shows each signal, its points and the sentence behind it; the points add up to the score.
2. **Meeting brief.** Press *Prepare my brief*. It streams in, line by line, with a Stop button. Each claim carries a source chip: select one and the page scrolls to the exact quote and focuses it.
3. **Guardrail.** Tick *Show the guardrail* and write it again. The writer adds two claims it cannot source; code removes both before they reach the screen and tells you why.
4. **Optimistic update.** On Meridian Foods (in legal review) press *Move to Negotiation*. The stage changes instantly, the server refuses, the change is undone and a message says why. On Kestrel Robotics the same button sticks.
5. **Practice calls.** Open the CFO, press the suggested lines in order, then *End call and score*. The buyer's mood and the scorecard move after every turn. Try a pressure line ("You must sign today") and watch the mood drop.
6. **Library.** Search "payback" in 3,000 assets, open one with the mouse or with arrow keys and Enter, and draft an email for a deal. Tick the check box to see an invented claim flagged and removed.
7. **Under the hood.** Live request counts (sent, 304, served from cache, cancelled), web vitals measured in your browser, bundle sizes and test counts written at build time.

## Why this fits Letter AI

The posting is for the founding frontend engineer: own the web app, React and Redux, Material UI, TypeScript, integrate with backend APIs using caching, automated UI testing, interest in generative AI. This demo is that job's first month as a working app.

| The posting asks for | Where it is here |
|---|---|
| React, Redux, TypeScript | Redux Toolkit with RTK Query for server state, slices for streams and the guided walk, a listener middleware that completes walk steps from the actions that prove them. TypeScript strict, no `any` outside one typed event shape. |
| Material UI | One theme in light and dark (remembered), responsive from 390 px to desktop, permanent rail on a laptop and bottom navigation on a phone. |
| Integrating with backend APIs, caching to improve performance | Every GET is cached in the browser and revalidated with an ETag; an unchanged list costs a header round trip and a 304. Optimistic writes with rollback. Searches cancel the request they replace. |
| Automated UI testing | 46 Vitest and Testing Library tests, an axe check on every screen, 24 pytest tests, and a Playwright walk of the live site. |
| Generative AI interfaces | Streamed text with stop and retry, clickable citations, a validator that removes claims with no source, and announcements for screen readers when a stream finishes. |
| Own the frontend: quality, scalability, maintainability | Route-level code splitting, a virtual list, a typed API layer, the decisions below. |

What this does not claim: it is not Letter AI's product, code or data. The writer and the buyer are rules, not a model, so the demo is free and repeatable; the streaming and validation layers are what a model would plug into. It runs in one small container, not on AWS. The author has not worked on Letter AI's code.

## Technical details

```
browser                                         container (FastAPI, one process)
  React 18 + MUI 6                                /api/deals, /api/deals/{id}        ETag, 304
  Redux Toolkit                                   PATCH /api/deals/{id}              stage rules, 409
   ├ RTK Query + ETag base query  <── JSON ──>    /api/library?q&type&status         search, ETag
   ├ stream thunks (fetch + reader) <── SSE ──    POST .../brief, .../draft, .../turn
   ├ slices: brief, draft, practice, ledger, ui, walk
   └ listener middleware (guided walk)            signals.py  practice.py  library.py (all rules, all tested)
```

- **Server state** (`web/src/store/api.ts`): RTK Query endpoints with tags. A small base query keeps the last ETag and body per URL and sends `If-None-Match`; on 304 it returns the stored body and records the bytes saved. Cache lifetime 120 s, refetch on mount after 20 s.
- **Optimistic stage change**: `changeStage` patches the deals list and the deal detail in the cache, and on error undoes both patches, raises a toast with the server's reason and completes a guided-walk step.
- **Streaming** (`web/src/store/sse.ts`, `streams.ts`): `fetch` plus a stream reader and a 20-line SSE parser, not `EventSource`, because the requests are POSTs that need an abort button. Tokens are batched to one dispatch per animation frame. A finished stream releases its abort controller; leaving the screen cancels one in flight.
- **Grounding**: the writer returns lines with the call snippets they cite. `validate_lines` drops any claim whose source does not exist in that deal or that has no source and no contact or calendar fact behind it. The library draft is checked sentence by sentence against the asset's own facts.
- **Scoring**: health is 62 plus the points of each fired rule (no economic buyer, quiet champion, no next step, price concern, competitor, security review, buyer says they are ready, dated reason to act, three people engaged). The arithmetic is shown on the page.
- **Practice engine** (`practice.py`): each seller line is classified (open question, acknowledgement, evidence, next step, pressure, rambling). Mood moves by fixed amounts; objections arrive on turns 2, 4 and 6; a next step asked for before mood 50 is premature. Every persona has a suggested six-line call that scores 100, and a test proves it.
- **Library**: one cached response of up to 3,000 rows, rendered through `@tanstack/react-virtual` (about 15 DOM rows). Arrow keys, Home, End and Page keys move through `role="listbox"` with `aria-activedescendant` only when the active row is in the DOM.
- **Accessibility**: skip link, landmarks, one h1 per screen, `aria-busy` while streaming, a polite live region for results rather than every token, focus moves to a cited quote, `prefers-reduced-motion` respected. axe runs in the test suite on every screen (colour contrast cannot be computed in jsdom, so that rule is off there and the palette is chosen against it).
- **Build**: Vite, vendor and route chunks; `scripts/build-info.mjs` writes gzip sizes and the test results into `dist/build-info.json`, which the *Under the hood* page reads. First load is about 194 KB gzip (mostly Material UI and React); screens load on demand.
- **Deploy**: one container (arm64, non-root, `$PORT`, `GET /health`). In-memory state per visitor, reset on **Reset** or after two hours. `oracle.conf` and the repository `DEPLOY.md` describe the host.

### Decisions and trade-offs

- **RTK Query plus a small ETag layer.** De-duplication, tags and optimistic patches come built in; conditional requests do not. The cache is per tab and not persisted. A service worker would add that, at the cost of a second cache to reason about.
- **Virtual list, not pagination.** 3,000 rows is one 40 KB response. At 300,000 rows the list would move to cursor pages.
- **Rules where a model would sit.** The writer, buyer and checker are deterministic. In production the writer is a model and the checker stays code.
- **Material UI first load.** The bundle is dominated by it. Tree-shaken imports and lazy screens keep the rest small; a lighter component set would save about 60 KB at the price of owning more components.
- **Not built here:** authentication, real call audio, persistence, AWS infrastructure, a design-system package, visual regression tests.

## Run and test

```bash
docker build -t letter-ai-demo . && docker run --rm -p 8080:8080 letter-ai-demo
```

Open http://127.0.0.1:8080. The image build runs the Python tests, the type check and the Vitest suite, and fails if any fail.

```bash
pip install -e ".[dev]" && pytest -q                 # 24 back-end tests
cd web && npm ci && npm run lint && npm test        # type check, 46 front-end tests with axe
npm run build                                        # also writes dist/build-info.json
```

`API_LATENCY_MS` (default 160) adds delay to reads so caching and optimistic updates are visible; `STREAM_DELAY_MS` (default 22) sets the pace of streamed words.
