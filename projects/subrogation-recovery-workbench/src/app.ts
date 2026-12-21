import express from "express";
import { seedCases, type ClaimCase } from "./data.ts";
import { draftLetter } from "./letter.ts";
import { SimAws } from "./pipeline.ts";
import { Collection } from "./store.ts";
import { screenCase } from "./subro.ts";

export function createApp(publicDir: string, cases = new Collection<ClaimCase>(seedCases()), aws = new SimAws()) {
  const app = express();
  app.use(express.json({ limit: "20kb" }));
  app.use(express.text({ type: "text/plain", limit: "20kb" }));

  app.get("/health", (_q, r) => void r.json({ ok: true }));

  app.post("/api/cases/query", (q, r) => {
    const { filter = {}, sort = { "priority": -1 } } = q.body ?? {};
    if (typeof filter !== "object" || filter === null) return void r.status(400).json({ error: "filter must be an object" });
    try {
      const rows = cases.find(filter).map((c) => ({ ...c, screen: screenCase(c) }));
      const key = Object.keys(sort)[0] ?? "priority";
      const dir = (Object.values(sort)[0] as number) === 1 ? 1 : -1;
      rows.sort((a, b) => {
        const g = (x: (typeof rows)[number]) => (key in x.screen ? (x.screen as Record<string, unknown>)[key] : (x as Record<string, unknown>)[key]) as number | string;
        return g(a) === g(b) ? 0 : (g(a) < g(b) ? -1 : 1) * dir;
      });
      r.json(rows);
    } catch (e) {
      r.status(400).json({ error: (e as Error).message });
    }
  });

  app.post("/api/cases/:id/letter", async (q, r) => {
    const c = cases.findOne({ id: q.params.id });
    if (!c) return void r.status(404).json({ error: "no such case" });
    const s = screenCase(c);
    if (!s.recoverable) return void r.status(409).json({ error: "this case is not recoverable", reasons: s.reasons });
    r.json(await draftLetter(c, s, q.ip ?? ""));
  });

  app.post("/api/cases/:id/send", (q, r) => {
    const c = cases.findOne({ id: q.params.id });
    if (!c) return void r.status(404).json({ error: "no such case" });
    const s = screenCase(c);
    if (!s.recoverable) return void r.status(409).json({ error: "this case is not recoverable", reasons: s.reasons });
    cases.updateOne({ id: c.id }, { status: "demand-sent" });
    r.json({ id: c.id, status: "demand-sent", forum: s.forum });
  });

  app.post("/api/events/claim-paid", async (q, r) => {
    const body = typeof q.body === "string" ? q.body : JSON.stringify(q.body ?? {});
    aws.enqueue("screen", body);
    await aws.drain();
    r.status(202).json(aws.snapshot());
  });

  app.get("/api/pipeline", (_q, r) => void r.json(aws.snapshot()));
  app.get("/api/pipeline/object", (q, r) => {
    const body = aws.s3.get(String(q.query.key ?? ""));
    if (body === undefined) return void r.status(404).json({ error: "no such object" });
    r.json({ key: q.query.key, body });
  });

  app.use(express.static(publicDir));
  return app;
}
