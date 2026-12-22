# shared-canvas-runs

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://shared-canvas-runs-demo.tanglement.dev

![the canvas after a run](docs/screenshot.png)

Creative teams chain AI models together: a brief becomes a prompt, then a still, a clip, music and a final cut. Each step costs money, some fail, and two people often edit at once. This canvas re-runs only what changed, keeps one failure from taking the rest down, and never silently overwrites a teammate. The content is invented and the models are stand-ins that draw simple pictures.

## Try it

1. Press **Run flow**. Six steps run, the still and the music side by side, and **Last run** reads *6 made, 0 reused, 89 credits spent*.
2. Click the **Music** node, type `fast drums` in **Mood** and press **Save change**. Music and Final cut read **out of date**. Press **Run flow**: *2 made, 4 reused, 20 credits spent, 69 saved*.
3. Click the **Brief** node, press **Teammate edits the brief in 5 s**, then type in **What the shot is about** and wait. A warning shows their text. Press **Save change**: your edit is refused and theirs stays.
4. Click the **Video** node, type `fail` in **Camera move**, press **Save change**, then **Run flow**. Video reads **failed**, Final cut reads **skipped**, and the other steps still finish.
5. Press **Open second window**. Click a node there and the first window shows who is on it.

## Why it is built this way

- Each result is filed under a hash of its settings and of everything upstream. Reuse and "out of date" follow from that, with no flags to keep in step.
- One object per canvas orders every edit. Text and model edits name the version they were typed against, so a late one is refused. Node moves simply take the last position, since nothing is lost.
- A step is tried twice, because model calls time out. If it still fails, only the steps that need its output are skipped.
- The same TypeScript rules check node types and loops on the server and in the tests, so a bad wire cannot get in through the API.

## Technical details

- React 19, React Flow and Zustand in the browser. tRPC on Node 22 for edits and runs, with zod checking input. A WebSocket sends each new state to everyone on the canvas.
- `src/shared` holds the graph and edit rules, `src/server` the run engine and canvas state, `src/web` the screen.
- Tests use the Node test runner: what re-runs after an edit, parallel branches, retry and skip, stale edits, wiring rules.
- You can also add nodes, drag between their dots to connect them, and double-click a wire to remove it.
- Not included: sign-in, saved canvases (state is in memory and a restart clears it), real model APIs, and merging two edits to the same text.

```sh
docker build -t shared-canvas-runs . && docker run -p 8080:8080 shared-canvas-runs
```
