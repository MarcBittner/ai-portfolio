# Comic shot editor: make a web comic without drawing

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://comic-shot-editor-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

Someone has a story for a web comic but cannot draw. Here they direct it like a film: pick the camera
shot, the scene, the characters, their moods and their lines, and the panel is drawn for them. Two
people saving at once do not silently overwrite each other, and published episodes scroll on a phone.

**Live demo: [comic-shot-editor-demo.tanglement.dev](https://comic-shot-editor-demo.tanglement.dev)**

The story and the characters are invented.

![The shot editor with a three panel comic](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/comic-shot-editor/docs/main.webp)

## Try it

1. Press **Reset sample comic**. Three panels appear under **Shots**.
2. Click the second panel, then press **close** next to **Shot**. The camera moves in on Ren.
3. In the speaker list above the line, choose Byte. **Editor checks** says Byte speaks but is not in the shot. Choose Ren again and press **Save draft**: you see the new revision number.
4. Press **Simulate a co-writer**, change the text of Ren's line and press **Save draft**. The save is refused and nothing is overwritten. Press **Load their version**.
5. Press **Publish episode** twice. The first press publishes an episode, the second says no duplicate was made. Follow **Open reader** to scroll it.

## What it does

| Part | What it does |
|---|---|
| Comic Shot Editor | Shot strip, live panel preview, cast, moods, lines and editor checks |
| Open reader | Published episodes as a scrolling page, with a link for each |
| Simulate a co-writer | Saves a new revision from the server's latest copy, so your screen goes stale |

## Why it is built this way

- **A panel is data, not a picture.** Shot, scene, cast and lines are stored, and one function draws them as SVG for both the editor and the reader. The limit: a change to the drawing code also changes how older episodes look.
- **A stale save is refused.** Each save names the revision it started from. The limit: there is no merge, so loading the newer draft drops your unsaved edits.
- **A published episode is a copy of one revision.** Later edits to the draft do not touch it, and publishing it again while it is still the current draft returns the same episode. The limits: saving again makes a new revision, which can become a second episode with the same content, and **Reset sample comic** deletes the episodes.
- **The server rebuilds what it saves.** It keeps known fields with allowed values, and it refuses to publish a comic with errors, such as a speaker who is not in the shot. The limit: a draft with those errors can still be saved.

![A save refused because another writer saved first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/comic-shot-editor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Editor in the browser] --> A[Next.js API routes]
  A --> V[Validate and review]
  V --> S[(SQLite: draft and episodes)]
  E --> R[renderPanel: SVG]
  S --> P[Reader page, rendered on the server] --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15, React 19 |
| Data | SQLite through better-sqlite3 |
| Drawing | SVG built from the panel data, with dialogue escaped |
| Tests | Vitest |

## Run it

Tried with Node 22.

```bash
npm ci
npm test
npm run dev
```

Then open http://localhost:3000. The database is the file `comic.db`, or the path in `COMIC_DB`.

## Technical details

- **Privacy:** there is no sign-in. All visitors share one draft and one list of episodes, so do not write anything private.
- **Limits:** up to 24 panels, two characters and three lines in a panel, and 240 characters in a line. Many emoji count as more than one character. Several long lines can run past the bottom of a panel. A line over 90 characters gets a warning that it is hard to read on a phone, without blocking publishing.
- **Checks before publishing:** an empty title, no panels, an empty bubble, a speaker who is not in the shot and the same character placed twice are errors.
- **Data:** the sample comic is written into the code. **Reset sample comic** restores it as a new revision.
- **Tests:** stale saves, validation, publishing one revision once, speaker checks, the long line warning, framing by shot, escaping, line wrapping and the 400 and 409 answers of the save route.
- **Not included:** sign-in, several comics, image upload and editing together in real time.
