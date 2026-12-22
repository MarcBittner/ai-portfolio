# collaborative-massing-editor

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://collaborative-massing-editor-demo.tanglement.dev

![Two architects' 3D views of one site, with a list of what both changed](docs/screenshot.png)

Two architects shape the same site at once, and one of them loses the connection. When they reconnect, both must end up with the same model, and neither should find out later that their change quietly vanished. This demo is a small 3D massing editor that does that, with named versions and clash checks. The site and buildings are invented.

## Try it

1. Open the page. The line at the top reads **Both copies are identical**. In Ben's panel press **Work offline**.
2. In Ana's panel type `16` in **Floors** and press Enter. In Ben's panel type `9` in **Floors** and press Enter. The top line reads **The two copies differ**.
3. In Ben's panel press **Reconnect**. The copies match again, and **Both changed the same thing** shows that 9 floors was kept and 16 set aside.
4. Press **Use 16 floors instead**. Both panels show 16, and **Over 45 m** flags Tower A.
5. Under **Versions**, press **Compare** then **Restore** next to **Opening scheme**. Under **Large project check**, press **20,000 blocks**.

## Why it is built this way

- Each property of a building (position, footprint, floors, use) merges on its own, so one person can move a tower while another changes its height and both changes survive.
- When two people change the same property, one wins by a fixed rule and the other value is shown with a button to take it back. Silent loss is the failure to avoid.
- Restoring a version makes ordinary new edits. History is never rewritten, and the restore reaches an offline colleague like any other change.
- Clashes are found with a spatial grid, so only nearby buildings are compared. The page can time it against comparing every pair and checks that both give the same answer.

## Technical details

- TypeScript throughout. React and three.js (WebGL) in the browser, a Node WebSocket server with `/health`.
- The model is a set of last-writer-wins registers ordered by a Lamport clock, so copies converge in any delivery order. Each edit records what its author was looking at, which is how true conflicts are told apart from later edits.
- A reconnecting editor asks only for the edits it has not seen, then sends its own.
- Tests cover convergence, conflict detection, restore, the grid against brute force, input checks, and a disconnect and reconnect over a real socket.
- Not included: sign-in, saving to disk (rooms live in memory and reset on restart), rotated or non-rectangular buildings, a general CRDT for text or lists. An edit to a building another person deleted is kept but stays hidden until restored.

```sh
docker build -t massing . && docker run -p 8080:8080 massing
```
