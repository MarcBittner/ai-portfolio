import express from "express";
import { seedDocs, seedPrs, type Comment, type Doc, type Pr } from "./data.ts";
import { reviewPr, verdict } from "./review.ts";

export function createApp(publicDir: string, state = { prs: seedPrs(), docs: seedDocs(), next: 1 }) {
  const app = express();
  app.use(express.json({ limit: "20kb" }));
  const pr = (id: unknown): Pr | undefined => state.prs.find((p) => p.id === Number(id));

  app.get("/health", (_q, r) => void r.json({ ok: true }));

  app.get("/api/prs", (_q, r) =>
    void r.json(state.prs.map((p) => {
      const { findings, process } = reviewPr(p);
      return { id: p.id, title: p.title, author: p.author, level: p.level, designDoc: p.designDoc, verdict: verdict(findings, process), comments: p.comments.length };
    })));

  app.get("/api/prs/:id", (q, r) => {
    const p = pr(q.params.id);
    if (!p) return void r.status(404).json({ error: "no such pull request" });
    const { findings, process } = reviewPr(p);
    const doc = state.docs.find((d) => d.id === p.designDoc) ?? null;
    r.json({ ...p, findings, process, verdict: verdict(findings, process), doc });
  });

  app.post("/api/prs/:id/comments", (q, r) => {
    const p = pr(q.params.id);
    if (!p) return void r.status(404).json({ error: "no such pull request" });
    const { file, line, body, rule } = q.body ?? {};
    if (typeof body !== "string" || !body.trim() || typeof file !== "string" || !Number.isInteger(line))
      return void r.status(400).json({ error: "file, line and body are required" });
    if (!p.files.some((f) => f.path === file && f.lines.some((l) => l.n === line)))
      return void r.status(400).json({ error: "that line is not in the diff" });
    const c: Comment = { id: state.next++, file, line, body: body.trim().slice(0, 600), ...(typeof rule === "string" ? { rule } : {}) };
    p.comments.push(c);
    r.status(201).json(c);
  });

  app.get("/api/docs", (_q, r) => void r.json(state.docs));

  app.post("/api/docs/:id/accept", (q, r) => {
    const d = state.docs.find((x) => x.id === q.params.id);
    if (!d) return void r.status(404).json({ error: "no such design doc" });
    if (!d.prs.length && d.decision.startsWith("Not decided")) return void r.status(409).json({ error: "a design doc with no decision cannot be accepted" });
    (d as Doc).status = "accepted";
    r.json(d);
  });

  app.use(express.static(publicDir));
  return app;
}
