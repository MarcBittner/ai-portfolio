# Design system workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://design-system-workbench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)

A change to a product's colours can make text hard to read without anyone noticing. This
page lets you edit a theme, see the parts restyle, and see which accessibility checks
fail before you publish.

**Live demo: [design-system-workbench-demo.tanglement.dev](https://design-system-workbench-demo.tanglement.dev)**

The theme names, form values and device names are invented sample data.

![The workbench with its component playground and three tabs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-system-workbench/docs/main.webp)

## Try it

1. On **1 · Components**, tick **icon only** and clear **Button label / aria-label**. The code snippet under the preview now has no `aria-label`.
2. Open **3 · Quality gate & release**. It shows "1 failing" and **Publish theme** is disabled. Go back and untick **icon only**.
3. Open **2 · Tokens & themes** and press **off-brand**. The preview restyles. On the third tab, four contrast checks now fail, each with its measured ratio.
4. Press **dark** on the second tab. On the third tab all checks pass, seven changes are listed and the suggested bump is "minor".
5. Press **Publish theme**. The page shows "tokens minor release queued with 7 change(s)".

## What it does

| Part | What it does |
|---|---|
| Components | A button playground with a code snippet, and a form with a labelled field and an error message |
| Tokens & themes | Pick light, dark or off-brand, or edit each colour and the corner radius, with a live preview |
| Quality gate & release | Lists each check as PASS or FAIL, shows what changed from the light theme, and holds the publish button |

## Why it is built this way

- **Contrast is measured, not judged by eye.** Five colour pairs are scored with the WCAG contrast formula. Text needs 4.5:1 and the input border 3:1. Limit: only those pairs. On the light theme, a white brand colour with dark button text passes, although the button fill then matches the page.
- **A failing check disables publishing.** The button also stays disabled when no token differs from the light theme. Limit: publishing is a demo. It shows a message and saves nothing.
- **Themes are values, not code.** Components read colours and corner radius from CSS variables, so a theme change needs no component edit. Limit: the badge stays fully round whatever the radius, and placeholder text keeps its default grey.
- **The version bump comes from the change.** A radius change alone is a patch, a colour change is minor, and changes with a failing check are major. Limit: the comparison is with the built-in light theme, even after you press publish.

![The quality gate blocking the off-brand theme with measured contrast ratios](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-system-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Theme tokens] -->|CSS variables| C[React components]
  T --> G[Contrast and naming checks]
  I[Labels typed on tab 1] --> G
  G --> P[Publish button]
  T --> D[Difference from light theme] --> V[Version bump]
  G --> V --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript and React 18 |
| Build | Vite |
| Styling | Tailwind CSS utilities backed by CSS variables |
| Tests | Vitest and React Testing Library |
| Serving | nginx serves the built files in the Docker image |

## Run it

Needs Node 20 or newer. From the repository root:

```bash
cd projects/design-system-workbench
npm install
npm run typecheck
npm test
npm run build
npm run dev
```

Open the address that Vite prints.

## Technical details

- **No backend:** everything runs in the browser. A reload returns to the light theme.
- **Checks:** five contrast pairs, a name for the button when **icon only** is ticked, and a visible label for the one field whose label you can edit. Other fields are not audited.
- **Contrast:** WCAG 2.x relative luminance, as written in `src/tokens.ts`.
- **Components:** button, badge, text field and a card made of a header and a body.
- **Health:** the Docker image answers `/health` with 200.
- **Tests:** they cover the contrast maths, the gate, the bump rule, the code snippet and the block-then-publish path. There is no browser test.
- **Not included:** a package to install the components from, saved releases, or any scan of rendered pages.
