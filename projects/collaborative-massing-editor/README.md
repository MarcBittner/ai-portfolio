# Two architects, one building model

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://collaborative-massing-editor-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![three](https://img.shields.io/badge/three-000000?logo=threedotjs&logoColor=white)](https://threejs.org/)

Two people shape the same building site, and one of them works offline for a while. When they
reconnect, both need the same model again. This is a small 3D editor for blocks on a site that
merges their edits and lists the collisions it detects.

**Live demo: [collaborative-massing-editor-demo.tanglement.dev](https://collaborative-massing-editor-demo.tanglement.dev)**

The site and buildings are invented.

![Two copies of the site, side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/collaborative-massing-editor/docs/main.webp)

## Try it

The page shows two copies of one site, Ana's and Ben's.

1. The line at the top reads "Both copies are identical". In Ben's panel press **Work offline**.
2. In Ana's panel type 16 in **Floors** and press Enter. In Ben's panel type 9 in **Floors** and press Enter. The top line says the copies differ.
3. In Ben's panel press **Reconnect**. The copies match again, and **Both changed the same thing** shows that 9 floors was kept and 16 set aside.
4. Press the button that offers 16 floors. Both panels show 16, and the height warning names Tower A.
5. Under **Versions**, press **Compare** and then **Restore** beside **Opening scheme**. Then, under **Large project check**, press the 20,000 blocks button.

## What it does

| Part | What it does |
|---|---|
| Two panels | Each holds its own copy, with a 3D view where the browser has WebGL, block fields and site figures |
| Conflict list | Shows the kept value and the set-aside value, with a button to take the second |
| Versions | Saves a named state, compares it with now and restores it |
| Large project check | Times two ways of finding overlapping blocks in your browser |

## Why it is built this way

- **Each property of a block merges on its own.** One person can move a block while another changes its height, and both changes survive. Limit: width and depth are one property, so changing one of each collides.
- **A collision is listed with both values.** A fixed rule picks a winner when an edit collides with one it had not seen, and the list offers the other value. Limit: a later edit can clear the entry, one set-aside value is listed for a property, and edits not yet sent can be lost when a connection fails.
- **Restoring a version makes new edits.** A restore is applied as ordinary edits. Limit: the restoring copy deletes the later blocks it knows about, a very large restore is lost, and versions live in the server's memory.
- **Overlaps are found with a grid.** The grid compares blocks that share a cell. Limit: blocks are upright rectangles that cannot be rotated.

![A collision listed with both values](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/collaborative-massing-editor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Ana's copy] <-->|WebSocket /sync| S[server.ts: rooms in memory]
  B[Ben's copy] <-->|WebSocket /sync| S
  A --> D[doc.ts: merge rules]
  B --> D
  S --> D
  A --> G[spatial.ts: overlaps]
  B --> G
```

## Stack

| Layer | Choice |
|---|---|
| Page | React and three.js, bundled with esbuild |
| Server | TypeScript on Node.js, `ws` for WebSockets |
| Merge | Last writer wins for each property, ordered by a logical clock |
| Tests | `node --test` and a type check |

## Run it

Needs Node.js 22 or later.

```bash
cd projects/collaborative-massing-editor
npm ci
npm run typecheck
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Rooms:** the page writes a room code into the address. Open that address in a second browser to join the room.
- **Limits:** a room takes up to 12 connections, and its edit log holds 4000 entries, the opening scheme included. It keeps up to 20 versions.
- **Message size:** the server closes a connection that sends more than 64 KB at once, such as hundreds of offline edits, and those edits are lost.
- **Input:** the server drops edits outside its ranges, such as floors outside 1 to 60.
- **Privacy:** there is no sign-in, so anyone with the address can edit the room. Do not put real project data in it.
- **Storage:** rooms live in memory and are lost when the server restarts.
- **Tests:** merging in any order, collisions, restore, the grid against comparing every pair, bad edits, and a reconnect over a real socket.
- **Not included:** accounts, saving to disk, rotated buildings, and merging of text or lists.
