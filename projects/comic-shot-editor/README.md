# comic-shot-editor

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://comic-shot-editor-demo.tanglement.dev

![shot editor with a three panel comic](docs/screenshot.png)

Someone has a story for a web comic but cannot draw. Here they direct it like a game level: pick the camera shot, the scene, the characters, their moods and their lines, and the panel is drawn for them. The work is saved without one writer silently overwriting another, and published episodes read well on a phone. The story and characters are invented.

## Try it

1. Press **Reset sample comic**. Three panels appear under **Shots**.
2. Click the second panel, then press **close** next to **Shot**. The camera moves in on Ren.
3. In the speaker list above the line, choose **Byte**. **Editor checks** says Byte speaks but is not in the shot. Choose **Ren** again and press **Save draft**: you see the new revision number.
4. Press **Simulate a co-writer**, change the text of Ren's line and press **Save draft**. The save is refused and nothing is overwritten. Press **Load their version**.
5. Press **Publish episode** twice. The first makes episode 1, the second says no duplicate was made. Press **Open reader** to scroll the episode.

## Why it is built this way

- A panel is stored as data (shot, scene, cast, lines), not as a picture. The editor and the reader draw it with the same function, so what the writer sees is what readers get.
- Each save says which revision it started from. A stale save gets a 409 and the newer draft, instead of the last writer winning.
- A published episode is a copy tied to one revision. Later edits cannot change what readers already saw, and a repeated publish request cannot create a second episode.
- The server rebuilds every saved comic from known fields and allowed values, and checks it again before publishing.

## Technical details

- Next.js 15 (App Router) and React 19 in TypeScript. API routes run on Node.
- SQLite through better-sqlite3. The reader page is rendered on the server.
- Panels are SVG built from the data. Dialogue is escaped.
- Tests (Vitest, run in CI): stale saves, validation, publish once, speaker checks, escaping, wrapping and API status codes.
- Not included: sign-in, several comics, image upload, real time co-editing. All visitors share one draft, and **Reset sample comic** restores it and removes episodes.

```sh
docker build -t comic-shot-editor . && docker run -p 8080:8080 comic-shot-editor
```
