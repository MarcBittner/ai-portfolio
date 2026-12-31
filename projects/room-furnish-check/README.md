# Furnish a room from a catalogue

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://room-furnish-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

"Furnish this room from the catalogue, with pieces that really fit." An AI model picks and places five or six
pieces; code checks them; a failed try goes back to the model with the reasons.

**Live demo: [room-furnish-check.demo.tanglement.ai](https://room-furnish-check.demo.tanglement.ai)**

The rooms, the catalogue and the prices are made up. The model's answers were recorded on 2026-12-31 (Claude
Sonnet); no model runs when you use the page.

## Try it

1. Press **Furnish this room**.
2. Press **Try 1** to see what the model got wrong.
3. Drag a piece, or lower the budget: the checks run again and the failing piece turns red.

## What is checked

Five or six catalogue pieces; all inside the room without overlap; nothing in the door's swing; a 36-inch walkway
from the door to every piece you walk up to; nothing taller than the sill in front of the window; total within
budget. The 36 inches is the clear width in the
[US accessibility standards, section 403.5.1](https://www.access-board.gov/ada/), borrowed here; it is not a rule
for private homes. The window rule is our own.

The propose, check, repair loop follows
[Building effective agents](https://www.anthropic.com/engineering/building-effective-agents).

## Limits

Pieces are boxes. The wish and which way a seat faces are not checked. The walkway is tested by moving a 36-inch
square over a 2-inch grid, so a gap is judged to within 2 inches. Twelve runs (16 tries), four a room, is a small sample.

## Code

| Part | Where |
|---|---|
| Checks, the same ones the page and the recording use | `web/check.ts` |
| Rooms and catalogue | `web/data.ts` |
| 3D view and dragging | `web/scene.ts` |
| Recording: prompt, model call, retry | `record/record.ts` |
| Every prompt and answer | `record/calls/` |

The page is plain TypeScript and three.js. The built files are committed in `app/static` and served by a small
FastAPI file.

    npm ci && npm run typecheck && npm test && npm run build
    uvicorn app.main:app --port 8080
