import { randomUUID } from "node:crypto";
import path from "node:path";
import express, { Request, Response } from "express";
import { CATALOG, Product } from "./catalog";
import { evaluate } from "./eval";
import { Chat, gatewayChat, suggest } from "./model";
import { Workflow, SupplierApi } from "./orders";
import { nightlyFeed, runNightly } from "./pricejob";
import { Line, matchList, packsFor, SAMPLE } from "./roomlist";
import { SearchIndex } from "./search";

interface Session { catalog: Map<string, Product>; flow: Workflow; lines: Line[]; listId: string; runs: Set<string>; night: number }

const MAX_SESSIONS = 300;

export function createApp(chat: Chat = gatewayChat, log: (e: object) => void = (e) => console.log(JSON.stringify(e))) {
  const app = express();
  const sessions = new Map<string, Session>();
  const counters: Record<string, number> = {};
  const count = (k: string, by = 1) => { counters[k] = (counters[k] ?? 0) + by; };
  const emit = (e: object) => {
    const { msg, state } = e as { msg?: string; state?: string };
    if (msg === "order.transition") count(`order.${state!.replace(/ /g, "_")}`);
    log({ service: "room-list-order-desk", ...e });
  };

  const fresh = (): Session => ({
    catalog: new Map(CATALOG.map((p) => [p.sku, p])), flow: new Workflow(new SupplierApi(), emit),
    lines: [], listId: randomUUID().slice(0, 8), runs: new Set(), night: 0,
  });
  const session = (req: Request): Session => {
    const id = String(req.header("x-session") ?? "anon").slice(0, 64);
    let s = sessions.get(id);
    if (!s) {
      if (sessions.size >= MAX_SESSIONS) sessions.delete(sessions.keys().next().value!);
      sessions.set(id, (s = fresh()));
    }
    return s;
  };
  const view = (s: Session) => ({
    lines: s.lines.map((l) => ({ ...l, product: l.sku ? s.catalog.get(l.sku) : null, options: l.candidates.map((c) => s.catalog.get(c)) })),
    orders: s.flow.orders, clockSeconds: s.flow.clock, faults: s.flow.api.faults, supplierAccepted: s.flow.api.acceptedCount,
  });
  const lineOf = (s: Session, req: Request) => s.lines.find((l) => l.n === Number(req.body?.line));

  app.use(express.json({ limit: "20kb" }));
  app.use(express.static(path.join(__dirname, "../../public")));
  app.get("/health", (_req, res) => void res.json({ ok: true }));
  app.get("/metrics", (_req, res) => void res.json({ sessions: sessions.size, counters }));
  app.get("/api/sample", (_req, res) => void res.json({ list: SAMPLE }));
  app.get("/api/eval", (_req, res) => void res.json(evaluate()));

  app.post("/api/match", (req: Request, res: Response) => {
    const list = req.body?.list;
    if (typeof list !== "string" || !list.trim()) return void res.status(400).json({ error: "Send a room list, one item per line" });
    const s = fresh();
    sessions.set(String(req.header("x-session") ?? "anon").slice(0, 64), s);
    s.lines = matchList(list.slice(0, 6000), new SearchIndex([...s.catalog.values()]));
    count("lists.matched");
    res.json(view(s));
  });

  app.post("/api/suggest", async (req: Request, res: Response) => {
    const s = session(req);
    const line = lineOf(s, req);
    if (!line || line.status !== "review") return void res.status(404).json({ error: "That line is not waiting for review" });
    const options = line.candidates.map((c) => s.catalog.get(c)!);
    count("model.calls");
    res.json(await suggest(line.room, line.text, options, chat, req.ip ?? "anon"));
  });

  app.post("/api/choose", (req: Request, res: Response) => {
    const s = session(req);
    const line = lineOf(s, req);
    const sku = String(req.body?.sku);
    if (!line || !line.candidates.includes(sku)) return void res.status(400).json({ error: "Pick one of the items offered for that line" });
    if (s.flow.orders.length) return void res.status(409).json({ error: "Orders already built. Match the list again to change lines." });
    const p = s.catalog.get(sku)!;
    const qty = Number(req.body?.qty ?? line.qty);
    if (!(qty > 0 && qty <= 100000)) return void res.status(400).json({ error: "Enter a quantity" });
    if (line.unit && line.unit !== p.unit) return void res.status(400).json({ error: `${p.name} is sold by ${p.unit}` });
    Object.assign(line, { status: "matched", sku, qty, unit: p.unit, ...packsFor(p, qty), reason: "Chosen by you" });
    res.json(view(s));
  });

  app.post("/api/orders", (req, res) => {
    const s = session(req);
    if (!s.lines.some((l) => l.status === "matched")) return void res.status(400).json({ error: "Match a room list first" });
    if (!s.flow.orders.length) s.flow.draft(s.lines, s.catalog, s.listId);
    res.json(view(s));
  });
  app.post("/api/submit", (req, res) => { const s = session(req); s.flow.submitAll(); res.json(view(s)); });
  app.post("/api/tick", (req, res) => { const s = session(req); s.flow.tick(); res.json(view(s)); });
  for (const action of ["replay", "approve"] as const) {
    app.post(`/api/${action}`, (req, res) => {
      const s = session(req);
      if (!s.flow[action](String(req.body?.order))) return void res.status(409).json({ error: `That order cannot be ${action === "replay" ? "replayed" : "approved"} now` });
      res.json(view(s));
    });
  }
  app.post("/api/nightly", (req, res) => {
    const s = session(req);
    // "again" repeats the last run date to show that the job does not apply twice.
    if (!req.body?.again || !s.night) s.night += 1;
    const date = `night-${s.night}`;
    const report = runNightly(date, nightlyFeed(s.catalog), s.catalog, s.runs, s.flow);
    emit({ msg: "pricejob.run", runDate: date, skipped: report.skipped, applied: report.applied.length, quarantined: report.quarantined.length });
    count("pricejob.quarantined", report.quarantined.length);
    res.json({ report, ...view(s) });
  });
  return app;
}
