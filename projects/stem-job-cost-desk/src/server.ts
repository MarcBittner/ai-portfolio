import { Hono } from "hono";
import { z } from "zod";
import { parseRange } from "./audio.ts";
import { TRACKS } from "./data.ts";
import { openDb } from "./db.ts";
import { blobKey, blobs, costSummary, jobView, recentJobs, recordDelivery, runJob, stemsFor, submit } from "./pipeline.ts";
import { RATES } from "./cost.ts";

const { db } = await openDb({ useSnapshot: process.env.NODE_ENV === "production" });
const pauseMs = Number(process.env.STEP_PAUSE_MS ?? 350);

const NewJob = z.object({
  trackId: z.string().min(1).max(64),
  op: z.enum(["separate", "preview"]),
  flaky: z.boolean().default(false),
});

export const app = new Hono();

app.use("*", async (c, next) => {
  await next();
  c.header("content-security-policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; media-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'");
  c.header("x-content-type-options", "nosniff");
});

const file = (path: string, type: string) => () =>
  new Response(Bun.file(new URL(path, import.meta.url)), { headers: { "content-type": type, "cache-control": "no-cache" } });

app.get("/", file("../public/index.html", "text/html; charset=utf-8"));
app.get("/style.css", file("../public/style.css", "text/css"));
app.get("/app.js", file("../dist/app.js", "text/javascript"));
app.get("/health", (c) => c.json({ status: "ok" }));
app.get("/api/tracks", (c) => c.json(TRACKS));
app.get("/api/rates", (c) => c.json(RATES));

app.post("/api/jobs", async (c) => {
  const idemKey = c.req.header("idempotency-key");
  if (!idemKey || idemKey.length > 80) return c.json({ error: "Idempotency-Key header (1-80 chars) is required" }, 400);
  const body = NewJob.safeParse(await c.req.json().catch(() => null));
  if (!body.success) return c.json({ error: "invalid job" }, 400);
  let result;
  try {
    result = await submit(db, { ...body.data, idemKey });
  } catch {
    return c.json({ error: "unknown track" }, 404);
  }
  if (!result.replayed) void runJob(db, result.job.id, { pauseMs }).catch((e) => console.error(e));
  return c.json({ id: result.job.id, replayed: result.replayed }, result.replayed ? 200 : 202);
});

app.get("/api/jobs", async (c) => c.json(await recentJobs(db)));
app.get("/api/jobs/:id", async (c) => {
  const view = await jobView(db, Number(c.req.param("id")));
  return view ? c.json(view) : c.json({ error: "no such job" }, 404);
});
app.get("/api/cost", async (c) => c.json(await costSummary(db)));

app.get("/audio/:track/:file", async (c) => {
  const stem = c.req.param("file").replace(/\.wav$/, "");
  const trackId = c.req.param("track");
  const blob = blobs.get(blobKey(trackId, stem));
  if (!blob) return c.json({ error: "not rendered yet: run a job for this track first" }, 404);
  const base = { "content-type": "audio/wav", "accept-ranges": "bytes", etag: blob.etag, "cache-control": "public, max-age=31536000, immutable" };
  if (c.req.header("if-none-match") === blob.etag) {
    await recordDelivery(db, trackId, stem, 0);
    return new Response(null, { status: 304, headers: base });
  }
  const size = blob.data.length;
  const range = parseRange(c.req.header("range"), size);
  if (range === "bad") return new Response(null, { status: 416, headers: { ...base, "content-range": `bytes */${size}` } });
  const [start, end] = range ? [range.start, range.end] : [0, size - 1];
  const part = blob.data.subarray(start, end + 1);
  await recordDelivery(db, trackId, stem, part.length);
  return new Response(part, {
    status: range ? 206 : 200,
    headers: { ...base, "content-length": String(part.length), ...(range ? { "content-range": `bytes ${start}-${end}/${size}` } : {}) },
  });
});

export { stemsFor };
export default { port: Number(process.env.PORT ?? 8080), fetch: app.fetch };
