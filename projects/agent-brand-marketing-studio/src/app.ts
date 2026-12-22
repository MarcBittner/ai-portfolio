import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { extname, join, normalize, sep } from "node:path";
import type pg from "pg";
import { z } from "zod";
import { passed, runChecks } from "./checks.js";
import { drafts, seed, stats } from "./db.js";
import { AGENTS, LISTINGS } from "./seed.js";
import { CHANNELS, IDEA_STATUSES, REJECT_REASONS, type Channel, type Draft } from "./shared.js";
import { schemaFor } from "./writer.js";
import { generate, type Model } from "./workflow.js";

class HttpError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

const Generate = z.object({
  listingId: z.string(), channel: z.enum(Object.keys(CHANNELS) as [Channel, ...Channel[]]), version: z.enum(["v1", "v2"]),
});
const Review = z.discriminatedUnion("action", [
  z.object({ action: z.literal("approve"), copy: z.record(z.string().max(2000)) }),
  z.object({ action: z.literal("reject"), reason: z.enum(REJECT_REASONS) }),
]);
const IdeaPatch = z.object({ status: z.enum(IDEA_STATUSES), note: z.string().max(300) });

const listing = (id: string) => {
  const found = LISTINGS.find((l) => l.id === id);
  if (!found) throw new HttpError(404, "Unknown listing");
  return { listing: found, agent: AGENTS.find((a) => a.id === found.agentId)! };
};
const view = (d: Omit<Draft, "address" | "agent">): Draft => {
  const l = listing(d.listingId);
  return { ...d, address: l.listing.address, agent: l.agent.name };
};

async function body(req: IncomingMessage): Promise<unknown> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 20_000) throw new HttpError(413, "Too large");
  }
  try { return JSON.parse(raw || "{}"); } catch { throw new HttpError(400, "Body is not JSON"); }
}

const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

async function file(res: ServerResponse, root: string, path: string) {
  const full = normalize(join(root, path === "/" ? "index.html" : path));
  if (!full.startsWith(normalize(root) + sep)) throw new HttpError(404, "Not found");
  const data = await readFile(full).catch(() => { throw new HttpError(404, "Not found"); });
  res.writeHead(200, { "content-type": TYPES[extname(full)] ?? "application/octet-stream" }).end(data);
}

export function createApp(pool: pg.Pool, model: Model | null, webRoot: string) {
  let lastModelCall = 0;
  async function api(req: IncomingMessage, path: string): Promise<unknown> {
    const route = `${req.method} ${path}`;
    if (route === "GET /api/state") {
      return { agents: AGENTS, listings: LISTINGS, drafts: (await drafts(pool)).map(view), ...(await stats(pool)) };
    }
    if (route === "POST /api/reset") { await seed(pool); return { ok: true }; }
    if (route === "POST /api/drafts") {
      const { listingId, channel, version } = Generate.parse(await body(req));
      // The model is shared with other visitors: one call every two seconds, the template writer otherwise.
      const free = Date.now() - lastModelCall > 2000;
      if (free) lastModelCall = Date.now();
      const visitor = String(req.headers["x-forwarded-for"] ?? "").split(",")[0].slice(0, 40);
      const r = await generate({ ...listing(listingId), channel, version }, free ? model : null, visitor, model && !free ? "model busy with another request" : undefined);
      const { rows } = await pool.query(
        `INSERT INTO drafts (listing_id, channel, version, copy, checks, steps, writer, first_pass)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8) RETURNING id`,
        [listingId, channel, version, JSON.stringify(r.copy), JSON.stringify(r.checks), JSON.stringify(r.steps), r.writer, r.firstPass],
      );
      return view((await drafts(pool, rows[0].id))[0]);
    }
    const review = route.match(/^POST \/api\/drafts\/(\d{1,9})\/review$/);
    if (review) {
      const draft = (await drafts(pool, Number(review[1])))[0];
      if (!draft) throw new HttpError(404, "Unknown draft");
      if (draft.status !== "review") throw new HttpError(409, "Already reviewed");
      const input = Review.parse(await body(req));
      if (input.action === "reject") {
        await pool.query("UPDATE drafts SET status='rejected', reason=$2 WHERE id=$1", [draft.id, input.reason]);
      } else {
        const l = listing(draft.listingId);
        const copy = schemaFor(draft.channel).parse(input.copy) as Record<string, string>;
        const checks = runChecks(copy, draft.channel, l.agent, l.listing, draft.version);
        if (!passed(checks)) {
          throw new HttpError(422, `Cannot approve. ${checks.filter((c) => !c.ok).map((c) => `${c.label}: ${c.detail}`).join(". ")}`);
        }
        const changed = Object.entries(copy).some(([k, v]) => v !== draft.copy[k]?.trim());
        await pool.query("UPDATE drafts SET status=$2, copy=$3, checks=$4 WHERE id=$1",
          [draft.id, changed ? "edited" : "approved", JSON.stringify(copy), JSON.stringify(checks)]);
      }
      return view((await drafts(pool, draft.id))[0]);
    }
    const idea = route.match(/^POST \/api\/ideas\/(\d{1,9})$/);
    if (idea) {
      const { status, note } = IdeaPatch.parse(await body(req));
      const { rowCount } = await pool.query("UPDATE ideas SET status=$2, note=$3 WHERE id=$1", [idea[1], status, note]);
      if (!rowCount) throw new HttpError(404, "Unknown idea");
      return { ok: true };
    }
    throw new HttpError(404, "Not found");
  }

  return createServer(async (req, res) => {
    const send = (status: number, data: unknown) =>
      res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(data));
    try {
      const path = new URL(req.url ?? "/", "http://x").pathname;
      if (path === "/health") { await pool.query("SELECT 1"); send(200, { ok: true }); }
      else if (path.startsWith("/api/")) send(200, await api(req, path));
      else await file(res, webRoot, path);
    } catch (e) {
      if (e instanceof HttpError) send(e.status, { error: e.message });
      else if (e instanceof z.ZodError) send(422, { error: "Invalid request" });
      else { console.error(e); send(500, { error: "Something went wrong" }); }
    }
  });
}
