import { randomUUID } from "node:crypto";
import express, { type Request, type Response } from "express";
import { AgentCalendar, type CalendarMode } from "./calendar";
import { AREAS, HOMES } from "./homes";
import { Ops } from "./ops";
import { DEFAULT_MONEY, readQuery, search, type Filters, type Money } from "./search";
import { BookingError, TourBook } from "./tours";

export interface Desk {
  calendar: AgentCalendar;
  book: TourBook;
  ops: Ops;
}

export interface Options {
  gateway?: string;
  webDir?: string;
  print?: (line: string) => void;
}

const MAX_DESKS = 200;

export function createApp({ gateway, webDir, print }: Options = {}) {
  const desks = new Map<string, Desk>();

  function makeDesk(): Desk {
    const calendar = new AgentCalendar();
    return { calendar, book: new TourBook(calendar), ops: new Ops(Date.now, print) };
  }

  // Each visitor gets a separate desk, so one person's outage drill does not reach another.
  function deskFor(req: Request): Desk {
    const id = String(req.headers["x-desk-id"] ?? "shared").slice(0, 40);
    let desk = desks.get(id);
    if (!desk) {
      desk = makeDesk();
      if (desks.size >= MAX_DESKS) desks.delete(desks.keys().next().value!);
      desks.set(id, desk);
    }
    return desk;
  }

  const app = express();
  app.disable("x-powered-by");
  app.use((_req, res, next) => {
    res.set({
      "content-security-policy": "default-src 'self'; style-src 'self' 'unsafe-inline'",
      "x-content-type-options": "nosniff",
      "x-frame-options": "DENY",
      "referrer-policy": "no-referrer",
    });
    next();
  });
  app.get("/health", (_req, res) => {
    res.json({ status: "ok", homes: HOMES.length });
  });
  app.use(express.json({ limit: "4kb" }));

  type Handler = (desk: Desk, req: Request, res: Response, requestId: string) => unknown;
  function route(method: "get" | "post", path: string, handler: Handler, measured = true) {
    app[method](path, async (req, res) => {
      const desk = deskFor(req);
      const requestId = randomUUID().slice(0, 8);
      const start = performance.now();
      res.set("x-request-id", requestId);
      try {
        await handler(desk, req, res, requestId);
      } catch (err) {
        if (err instanceof BookingError) res.status(err.status).json({ error: err.message, openSlots: err.openSlots, requestId });
        else {
          desk.ops.log({ level: "error", requestId, event: "unhandled", detail: String(err) });
          res.status(500).json({ error: "Something went wrong.", requestId });
        }
      }
      if (measured) desk.ops.record(requestId, `${method.toUpperCase()} ${path}`, res.statusCode, Math.round(performance.now() - start));
    });
  }

  const money = (q: Record<string, unknown>): Money => {
    const num = (v: unknown, fallback: number, max: number) => {
      const n = Number(v ?? fallback);
      return Number.isFinite(n) && n >= 0 && n <= max ? n : fallback;
    };
    return { downPayment: num(q.down, DEFAULT_MONEY.downPayment, 10_000_000), ratePct: num(q.rate, DEFAULT_MONEY.ratePct, 20) };
  };

  route("get", "/api/homes", (_desk, req, res) => {
    const q = req.query as Record<string, string | undefined>;
    const filters: Filters = {
      kind: q.kind === "buy" ? "buy" : "rent",
      area: AREAS.includes(q.area ?? "") ? q.area : undefined,
      minBeds: Number(q.beds) || undefined,
      maxMonthly: Number(q.max) || undefined,
      pets: q.pets === "1",
      parking: q.parking === "1",
    };
    res.json({ homes: search(filters, money(q)), areas: AREAS });
  });

  route("post", "/api/ask", async (_desk, req, res) => {
    const text = String(req.body?.text ?? "").trim().slice(0, 200);
    if (!text) return void res.status(400).json({ error: "Type what you are looking for." });
    res.json(await readQuery(text, gateway));
  });

  route("get", "/api/homes/:id/slots", (desk, req, res) => {
    res.json({ days: desk.book.openSlots(String(req.params.id)) });
  });

  route("post", "/api/tours", async (desk, req, res, requestId) => {
    const b = req.body ?? {};
    const input = {
      homeId: String(b.homeId ?? ""),
      day: String(b.day ?? ""),
      time: String(b.time ?? ""),
      name: String(b.name ?? ""),
      email: String(b.email ?? ""),
    };
    const key = String(req.headers["idempotency-key"] ?? randomUUID()).slice(0, 60);
    const { tour, repeated } = await desk.book.book(input, key);
    desk.ops.log({
      level: tour.status === "confirmed" ? "info" : "warn",
      requestId,
      event: repeated ? "tour.repeat_ignored" : "tour.booked",
      detail: `${tour.id} ${tour.homeId}: ${tour.note}`,
    });
    res.status(repeated ? 200 : tour.status === "confirmed" ? 201 : 202).json({ tour, repeated, requestId });
  });

  route("get", "/api/tours", (desk, _req, res) => {
    res.json({ tours: desk.book.tours });
  }, false);

  route("get", "/api/ops", (desk, _req, res) => {
    res.json({
      ...desk.ops.snapshot(desk.book.waiting().length),
      calendar: { mode: desk.calendar.mode, breakerOpen: desk.calendar.breakerOpen },
    });
  }, false);

  route("post", "/api/drill/calendar", (desk, req, res, requestId) => {
    const mode = req.body?.mode as CalendarMode;
    if (!["healthy", "slow", "down"].includes(mode)) return void res.status(400).json({ error: "Unknown mode." });
    desk.calendar.setMode(mode);
    desk.ops.log({ level: "warn", requestId, event: "drill.calendar", detail: `calendar set to ${mode}` });
    res.json({ mode });
  }, false);

  route("post", "/api/drill/rival", async (desk, req, res, requestId) => {
    const b = req.body ?? {};
    const { tour } = await desk.book.book(
      { homeId: String(b.homeId), day: String(b.day), time: String(b.time), name: "Another buyer", email: "other@example.com" },
      randomUUID(),
    );
    desk.ops.log({ level: "info", requestId, event: "drill.rival", detail: `${tour.id} took ${tour.day} ${tour.time}` });
    res.status(201).json({ tour });
  }, false);

  route("post", "/api/reset", (desk, _req, res) => {
    Object.assign(desk, makeDesk());
    res.json({ ok: true });
  }, false);

  async function retry() {
    for (const desk of desks.values()) {
      for (const tour of await desk.book.retryWaiting())
        desk.ops.log({ level: "info", requestId: "retry", event: "tour.confirmed", detail: `${tour.id} after ${tour.attempts} attempts` });
    }
  }

  if (webDir) app.use(express.static(webDir));
  return { app, retry };
}
