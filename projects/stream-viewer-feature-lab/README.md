# stream-viewer-feature-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://stream-viewer-feature-lab-demo.tanglement.dev

![watch page with player and live chat](docs/screenshot.png)

Viewers on weak connections see frozen video and a chat that falls behind. This watch page lowers picture quality before the video stalls, keeps chat usable through a dropped connection, and shows the agreed pass or fail checks next to the feature. The stream, viewers and chat are invented.

## Try it

1. Watch the stats under the picture: quality climbs to 1080p on the good connection.
2. Set **Simulated network** to **Congested**: quality steps down to protect the buffer. Set it to **Offline**: the player buffers and chat shows it is reconnecting. Set it back to **Good** and both recover.
3. Choose **Congested** again and set **Quality** to **1080p**. Auto no longer overrides you, and stalls are your choice.
4. In chat, send a message containing a link, or two messages at once. Each refusal is explained beside the box.
5. Open **Ticket and checks** and press **Run all checks**. Eight checks run and each shows what it measured.

## Why it is built this way

- Which quality to play and when a stall starts are small pure functions, so they are easy to test and review.
- The checks on screen run the same playback and chat rules the tests do, so a plain sentence from a product owner becomes something anyone can click.
- A refused message gets a readable reason next to the input, not a silent drop.
- There is no real video: the picture is drawn on a canvas and the network is a fixed profile, so every run behaves the same.

## Technical details

- React 18 and TypeScript bundled with esbuild (`web/`), a Python 3.11 FastAPI chat service (`src/viewerlab`), one container.
- `web/src/player.ts` holds the playback rules and `src/viewerlab/chat.py` the chat rules: 200 characters, no links, a blocked phrase list, one message per 1.5 seconds.
- Tests: `node:test` for playback and chat state (`cd web && npm test`), pytest for the chat rules and API.
- Not included: real video or adaptive streaming library, websockets (chat polls), stored chat, sign-in.

```sh
docker build -t stream-viewer-feature-lab . && docker run -p 8080:8080 stream-viewer-feature-lab
```
