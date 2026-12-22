# drawing-revision-impact-check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://drawing-revision-impact-check-demo.tanglement.dev

![Revision A and B callouts side by side, the tube sheet with the thin wall marked red, and the parts with a disposition each](docs/screenshot.png)

A shop has already made parts when engineering releases a new revision of the drawing. Someone has to work out which parts no longer pass and whether each can be reworked. This demo reads both revisions of a heat exchanger tube sheet, rechecks the inspection readings for every part, and drafts the change note for the floor. All drawings, serial numbers and readings are invented.

## Try it

1. Press **Reset sample data**. The top line reads **5 of 8** tube sheets held at rev B.
2. In **Parts and what to do with them**, find **TS-1045**: it passes rev A, fails rev B, and its disposition is **rework** (cut the groove deeper).
3. Press **Draft change note**. The note lists the changed callouts and every held serial number.
4. Under **Load inspection readings**, press **Load readings**. It reports 2 accepted and 2 rejected with a reason each, and **TS-1045** now passes.
5. Under **Try your own revision**, change the line `GROOVE_DEPTH 5.20 +0.10/-0.05` to `GROOVE_DEPTH 5.00 +0.25/-0.25` and press **Check this drawing**. The top line reads **4 of 8** and does not count the groove any more.

## Why it is built this way

- Dispositions come from arithmetic on the drawing limits, never from a model. A small hole can be reamed; a large one cannot have metal put back, so it goes to engineering review.
- Holes are compared through a grid hash, so finding moved holes and thin walls only looks at neighbours. Holes that stayed put are matched first.
- The gasket joint is shown both worst case and statistical (RSS), because rev B passes one and not the other.
- A language model may write the change note, and code checks it: every held serial, every new value, no invented part. Otherwise the plain template is shown and the screen says so.

## Technical details

- TypeScript throughout: Node.js 22 with Express, React 18 built with Vite, PostgreSQL through `pg` with parameterised SQL.
- The drawing reader handles ASCII DXF `CIRCLE` and `TEXT` entities. Callouts are text lines such as `TUBE_HOLE_DIA 19.30 +0.08/-0.05`. Other entities and real dimension objects are not read.
- Readings load from CSV. One row per serial and feature, so sending a file twice changes nothing.
- Each analysis records the time and item count of every stage, shown at the bottom of the page.
- API: `GET /api/analysis`, `GET /api/drawings`, `POST /api/drawings/b`, `POST /api/measurements`, `POST /api/note`, `POST /api/reset`, `GET /health`.
- One Docker image with its own PostgreSQL, or `DATABASE_URL`. Data resets on restart, and visitors share it.
- Tests: Vitest for parsing, geometry, dispositions and the note check, and the API against a real PostgreSQL.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, drawing images or PDF input, an engineering standard's rules.

```sh
docker build -t drawing-revision-impact-check . && docker run -p 8080:8080 drawing-revision-impact-check
```
