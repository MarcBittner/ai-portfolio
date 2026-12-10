import { readFileSync } from "node:fs";
import { Hono } from "hono";
import { APPS, NEIGHBOR, source } from "./catalog.js";
import { evaluate } from "./eval.js";
import { CEILING, clamp, FLOOR, inspect, mainRisk, ruleLimits } from "./limits.js";
import { size } from "./llm.js";
import { runLoad } from "./load.js";

export const api = new Hono();
let busy = false;

const find = (id: unknown) => APPS.find((a) => a.id === id);
const body = async (req: { json: () => Promise<unknown> }) => ((await req.json().catch(() => ({}))) ?? {}) as Record<string, any>;

api.get("/health", (c) => c.json({ ok: true }));

api.get("/api/apps", (c) =>
  c.json({
    apps: APPS.map((a) => ({ ...a, source: source(a.id) })),
    neighbor: { id: NEIGHBOR, source: source(NEIGHBOR) },
    floor: FLOOR,
    ceiling: CEILING,
  }),
);

api.get("/api/eval", (c) => c.json(evaluate()));

api.post("/api/deploy", async (c) => {
  const b = await body(c.req);
  const app = find(b.app);
  if (!app) return c.json({ error: "unknown app" }, 404);
  const code = source(app.id);
  const findings = inspect(code);
  const risk = mainRisk(findings);
  if (risk === "forbidden") return c.json({ refused: true, risk, findings });
  const visitor = c.req.header("x-forwarded-for")?.split(",")[0] ?? "local";
  return c.json({ refused: false, risk, findings, sizing: await size(code, risk, findings.map((f) => f.text).join("; "), visitor, b.useModel !== false) });
});

api.post("/api/run", async (c) => {
  const b = await body(c.req);
  const app = find(b.app);
  if (!app) return c.json({ error: "unknown app" }, 404);
  const risk = mainRisk(inspect(source(app.id)));
  if (app.deployOnly || risk === "forbidden") return c.json({ error: "this app was refused at deploy and never runs" }, 403);
  if (busy) return c.json({ error: "another load run is in progress, try again in 10 seconds" }, 429);
  busy = true;
  try {
    const { limits, clamped } = clamp(b.limits ?? {}, ruleLimits(risk));
    const off = await runLoad(app.id, app.traffic, null);
    const on = await runLoad(app.id, app.traffic, limits);
    return c.json({ limits, clamped, off, on });
  } finally {
    busy = false;
  }
});

const asset = (name: string) => readFileSync(new URL(`../public/${name}`, import.meta.url), "utf8");
api.get("/", (c) => c.html(asset("index.html")));
api.get("/app.js", (c) => c.body(asset("app.js"), 200, { "content-type": "text/javascript" }));
