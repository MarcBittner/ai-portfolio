# Design system workbench

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A small UI platform on one page. It shows how a shared component library, design tokens and an automated accessibility gate fit together, so a product team can change a theme and know at once whether it is safe to ship.

## Try it (about 3 minutes)

1. **Components.** Change the button's variant, size and label. The usage snippet under the preview updates. Tick "icon only" and empty the label: the button now has no accessible name.
2. **Tokens & themes.** Switch to "off-brand". The palette looks fine and every component restyles with no code change. Edit a colour or the radius and watch the preview.
3. **Quality gate & release.** The gate checks the tokens and components against WCAG contrast and naming rules. "off-brand" fails, the Publish button is disabled and the failing rule names the ratio. Switch to "dark": it passes, the diff against the published theme is listed with a suggested version bump, and Publish works.

## What is in it

- Reusable React + TypeScript components (button, badge, text field, a compound card) styled only through Tailwind utilities backed by CSS variables.
- Tokens as the single source for colour and radius; themes are plain objects.
- A gate that turns accessibility rules into pass/fail checks with the measured value, and blocks publishing on any failure.
- Token diff to version bump: radius only is a patch, a colour change a minor, a failing gate a major.
- Unit and component tests (Vitest, React Testing Library) for the contrast maths, the gate and the click-through above.

## Technical details

React 18, TypeScript (strict), Vite, Tailwind CSS 3, Vitest, React Testing Library. No backend: the page is static and served by nginx (`/health` returns 200). Contrast uses the WCAG 2.x relative-luminance formula; text needs 4.5:1, borders 3:1.

Run it: `npm install && npm run dev`. Checks: `npm run typecheck && npm test && npm run build`.
