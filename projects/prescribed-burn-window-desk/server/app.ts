import express, { type NextFunction, type Request, type Response } from "express";
import { randomUUID } from "node:crypto";
import { existsSync } from "node:fs";
import { join } from "node:path";
import type { Db } from "./db";
import { liveWeather, UpstreamError } from "./nws";
import { assess, type Weather } from "./rules";
import { DAY_COUNT, RECEPTORS, sampleForecast, UNITS } from "./seed";

export const ROLES = { planner: "Burn boss", officer: "Fire management officer", viewer: "Read only" } as const;
type Role = keyof typeof ROLES;
type RequestRow = { id: string; unit_id: string; burn_date: string; status: string; weather: string; note: string; created_at: string };

class HttpError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

// Dates are calendar days where the burn units are.
export function burnDate(day: number, now = new Date()) {
  const d = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Denver" }).format(now);
  return new Date(Date.parse(`${d}T12:00:00Z`) + day * 86_400_000).toISOString().slice(0, 10);
}

const dayOf = (v: unknown) => {
  const n = Number(v);
  if (!Number.isInteger(n) || n < 0 || n >= DAY_COUNT) throw new HttpError(422, `day must be 0 to ${DAY_COUNT - 1}`);
  return n;
};
const unitOf = (id: unknown) => {
  const i = UNITS.findIndex((u) => u.id === id);
  if (i < 0) throw new HttpError(404, "No such burn unit");
  return { unit: UNITS[i]!, index: i };
};
const visitorOf = (req: Request) => {
  const v = req.get("x-visitor") ?? "";
  if (!/^[a-z0-9-]{8,64}$/i.test(v)) throw new HttpError(400, "Missing x-visitor header");
  return v;
};
const roleOf = (req: Request, allowed: Role): Role => {
  const r = req.get("x-role") as Role;
  if (r !== allowed) throw new HttpError(403, `Only the ${ROLES[allowed].toLowerCase()} can do this`);
  return r;
};
const textOf = (v: unknown) => (typeof v === "string" ? v.trim().slice(0, 500) : "");

export function createApp(db: Db, opts: { webDir?: string; fetcher?: typeof fetch; now?: () => Date } = {}) {
  const app = express();
  const now = opts.now ?? (() => new Date());
  app.disable("x-powered-by");
  app.use(express.json({ limit: "4kb" }));
  app.use("/api", (_req, res, next) => { res.set("Cache-Control", "private, no-store"); next(); });

  const route = (fn: (req: Request, res: Response) => Promise<unknown>) => (req: Request, res: Response, next: NextFunction) => {
    fn(req, res).then((body) => { res.json(body); }, next);
  };
  const log = (visitor: string, unit: string, actor: string, action: string, detail: string) =>
    db.run("INSERT INTO audit (id, visitor, unit_id, actor, action, detail, logged_at) VALUES (@id, @visitor, @unit, @actor, @action, @detail, @at)",
      { id: randomUUID(), visitor, unit, actor, action, detail, at: now().toISOString() });

  app.get("/health", route(async () => ({ ok: true, database: db.engine })));

  app.get("/api/meta", route(async () => ({
    database: db.engine,
    days: Array.from({ length: DAY_COUNT }, (_, i) => burnDate(i, now())),
    receptors: RECEPTORS,
  })));

  app.get("/api/units", route(async (req) => {
    const day = dayOf(req.query.day ?? 0);
    const date = burnDate(day, now());
    const open = await db.query<RequestRow>("SELECT * FROM requests WHERE visitor = @visitor AND burn_date = @date ORDER BY created_at", { visitor: visitorOf(req), date });
    return UNITS.map((unit, i) => {
      const weather = sampleForecast(i, day);
      const r = open.filter((x) => x.unit_id === unit.id).pop();
      return {
        ...unit, weather, ...assess(unit, weather, RECEPTORS),
        request: r ? { id: r.id, status: r.status, note: r.note, weather: JSON.parse(r.weather) as Weather } : null,
      };
    });
  }));

  app.get("/api/units/:id/live", route(async (req) => {
    const { unit } = unitOf(req.params.id);
    const weather = await liveWeather(unit, burnDate(dayOf(req.query.day ?? 0), now()), opts.fetcher);
    return { weather, ...assess(unit, weather, RECEPTORS) };
  }));

  app.post("/api/requests", route(async (req, res) => {
    const visitor = visitorOf(req);
    const role = roleOf(req, "planner");
    const { unit, index } = unitOf(req.body?.unitId);
    const day = dayOf(req.body?.day);
    const date = burnDate(day, now());
    const weather = sampleForecast(index, day);
    if (assess(unit, weather, RECEPTORS).verdict === "out") throw new HttpError(409, `${unit.name} is outside its prescription on ${date}`);
    const [{ n }] = await db.query<{ n: number }>("SELECT COUNT(*) AS n FROM requests WHERE visitor = @visitor", { visitor }) as [{ n: number }];
    if (n >= 100) throw new HttpError(429, "Request limit reached. Reset the sample data.");
    const id = randomUUID();
    try {
      await db.run("INSERT INTO requests (id, visitor, unit_id, burn_date, status, weather, note, created_at) VALUES (@id, @visitor, @unit, @date, 'pending', @weather, '', @at)",
        { id, visitor, unit: unit.id, date, weather: JSON.stringify(weather), at: now().toISOString() });
    } catch (e) {
      if (/unique|duplicate/i.test((e as Error).message)) throw new HttpError(409, `${unit.name} already has an open request for ${date}`);
      throw e;
    }
    await log(visitor, unit.id, ROLES[role], "Requested ignition", `${unit.name} for ${date}`);
    res.status(201);
    return { id, status: "pending" };
  }));

  app.post("/api/requests/:id/decision", route(async (req) => {
    const visitor = visitorOf(req);
    const role = roleOf(req, "officer");
    const decision = req.body?.decision;
    if (decision !== "approved" && decision !== "returned") throw new HttpError(422, "decision must be approved or returned");
    const note = textOf(req.body?.note);
    const [row] = await db.query<RequestRow>("SELECT * FROM requests WHERE id = @id AND visitor = @visitor", { id: String(req.params.id), visitor });
    if (!row) throw new HttpError(404, "No such request");
    const { unit } = unitOf(row.unit_id);
    const { verdict } = assess(unit, JSON.parse(row.weather) as Weather, RECEPTORS);
    if (decision === "returned" && note.length < 10) throw new HttpError(422, "Say why you are returning it (10 characters or more)");
    if (decision === "approved" && verdict === "smoke" && note.length < 10) throw new HttpError(422, "Smoke reaches a sensitive site. Record the mitigation (10 characters or more) before approving.");
    const changed = await db.run("UPDATE requests SET status = @status, note = @note WHERE id = @id AND visitor = @visitor AND status = 'pending'",
      { status: decision, note, id: row.id, visitor });
    if (!changed) throw new HttpError(409, "This request was already decided");
    await log(visitor, unit.id, ROLES[role], decision === "approved" ? "Approved ignition" : "Returned request", `${unit.name} for ${row.burn_date}${note ? `: ${note}` : ""}`);
    return { id: row.id, status: decision };
  }));

  app.get("/api/audit", route(async (req) =>
    (await db.query("SELECT * FROM audit WHERE visitor = @visitor ORDER BY logged_at DESC", { visitor: visitorOf(req) })).slice(0, 50)));

  app.post("/api/reset", route(async (req) => {
    const visitor = visitorOf(req);
    await db.run("DELETE FROM requests WHERE visitor = @visitor", { visitor });
    await db.run("DELETE FROM audit WHERE visitor = @visitor", { visitor });
    return { ok: true };
  }));

  app.use("/api", (_req, res) => { res.status(404).json({ error: "Not found" }); });
  if (opts.webDir && existsSync(opts.webDir)) {
    app.use(express.static(opts.webDir));
    app.get("*", (_req, res) => res.sendFile(join(opts.webDir!, "index.html")));
  }
  app.use((err: Error & { status?: number }, _req: Request, res: Response, _next: NextFunction) => {
    const status = err instanceof UpstreamError ? 424 : err.status ?? 500;
    if (status === 500) console.error(err);
    res.status(status).json({ error: status === 500 ? "Something went wrong on the server" : err.message });
  });
  return app;
}
