# Generated UI workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://generated-ui-workbench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

When software builds a screen from a sentence, someone has to stop it using parts that
do not exist or colours people cannot read. This app turns a request into edits, checks
them against a parts list and an accessibility audit, and shows the result.

**Live demo: [generated-ui-workbench.demo.tanglement.ai](https://generated-ui-workbench.demo.tanglement.ai)**

The products are invented, and no AI model is called: fixed rules read your words.

![A generated sign-up form with a contrast finding that turns Publish off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/generated-ui-workbench/docs/main.webp)

## Try it

1. Press the suggestion that begins **Add a sign-up form with email and password**. A form appears and the status reads "Audit clean."
2. Press **Make the button yellow**. A contrast finding appears under **Accessibility gate** and **Publish** turns off.
3. Press **Make the button red**. The step reads "blocked", because red is not one of the allowed tones, and the form does not change.
4. Press **Add a delete icon button**, then press **Apply fix** on both findings. **Publish** turns on.
5. Press **Add a carousel of featured items**. It is blocked: the library has no carousel.

## What it does

| Part | What it does |
|---|---|
| Ask | A box and six suggestions, a log of applied, blocked and skipped steps, undo and reset |
| Preview | Draws the page with the shared parts and holds the Publish button |
| Accessibility gate | Lists findings, each with a fix button |
| Generated TSX | Shows the page tree written out as code text |
| Data layer | Counts successful product fetches and tables served from the cache |
| Performance | Compares drawing 5,000 rows with drawing a window of them |

## Why it is built this way

- **Edits are data, checked against a parts list.** An edit inserts parts or sets a property. Eight part types have set properties, values and nesting, and a page is capped at 40 parts, counting its outer container. The limit: the planner is a small set of word rules, so many requests are skipped.
- **Publish stays off while the audit has findings.** It checks button names, field labels, heading jumps, table captions and the contrast of button and badge tones. The limit: these are five narrow checks, a label of only spaces passes, and publishing only shows a message.
- **One set of typed components draws the page.** The preview maps each part type to a React component, so parts are built the same way. The limit: the TSX tab is text for reading and is not compiled.
- **Product data is kept apart from the page.** Zustand holds the page and undo history, and React Query treats the products as fresh for 60 seconds. The limit: after that, a new table fetches them again.

![The performance tab comparing all rows with a windowed list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/generated-ui-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Your request] --> P[Word-rule planner]
  P --> V[Parts list check]
  V --> S[(Zustand page store)]
  S --> R[React renderer]
  S --> A[Accessibility audit]
  R -->|GET /api/products| N[Node server]
```

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, React 18, Vite |
| State | Zustand, React Query |
| Server | Node `http` module |
| Tests | Vitest, Testing Library |

## Run it

Needs Node 22.

```bash
cd projects/generated-ui-workbench
npm install
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in, and your request is read in the browser and not sent to the server.
- **Limits:** one page, held in the browser tab and lost on reload.
- **Data:** the server makes 40 invented products and waits 350 milliseconds before answering. A table shows the first eight.
- **Performance tab:** times are measured in your browser and will differ between machines. In windowed mode about 14 rows are in the page at the top of the list. Switching to it after scrolling can show an empty list until you scroll.
- **Tests:** the parts check, planner, audit, the button name fix, window bounds, and the app's publish gate, blocked step, undo and cache.
- **Not included:** a language model, saved pages or real publishing.
