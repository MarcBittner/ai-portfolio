import { createHash, randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { Hono, type Context } from "hono";
import { getCookie, setCookie } from "hono/cookie";
import { APPS, NEIGHBOR, source } from "./catalog.js";
import { evaluate } from "./eval.js";
import { CEILING, clamp, FLOOR, inspect, mainRisk, ruleLimits, type Finding, type Limits, type Risk } from "./limits.js";
import { size, type Sizing } from "./llm.js";
import { runLoad, type RunResult } from "./load.js";
import { RunQueue, type Job } from "./queue.js";
import { Visitors } from "./visitors.js";

export interface Deploy { app: string; refused: boolean; risk: Risk; findings: Finding[]; sizing?: Sizing }
export interface Run { app: string; limits: Limits; clamped: string[]; off: RunResult; on: RunResult }
interface Visitor { deploy?: Deploy; run?: Run; jobs: Job<Run>[] }

const MAX_WAITING = 8;
const MAX_UNFINISHED_PER_VISITOR = 3;
const LOST = 'This run is no longer on the server. Press "Run the load test" again.';

const find = (id: unknown) => APPS.find((a) => a.id === id);
const body = async (req: { json: () => Promise<unknown> }) => ((await req.json().catch(() => ({}))) ?? {}) as Record<string, any>;
const asset = (name: string) => readFileSync(new URL(`../public/${name}`, import.meta.url), "utf8");
const unfinished = (j: Job<Run>) => j.state === "waiting" || j.state === "running";

export function createApi({ runMs = 4000, maxVisitors = 300, load = runLoad } = {}) {
  const api = new Hono();
  const queue = new RunQueue<Run>(MAX_WAITING);
  const clear = (v: Visitor) => {
    v.jobs.forEach((j) => queue.drop(j));
    v.jobs = [];
    v.deploy = v.run = undefined;
  };
  const visitors = new Visitors<Visitor>(maxVisitors, () => ({ jobs: [] }), clear);
  const visitor = (c: Context): Visitor => {
    const known = visitors.find(getCookie(c, "visitor"));
    if (known) return known;
    const { id, data } = visitors.create();
    setCookie(c, "visitor", id, { httpOnly: true, sameSite: "Lax", path: "/", secure: c.req.header("x-forwarded-proto") === "https" });
    return data;
  };

  api.use("/api/*", async (c, next) => {
    await next();
    c.header("cache-control", "no-store");
  });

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

  api.get("/api/state", (c) => {
    const v = visitor(c);
    return c.json({ app: v.deploy?.app, deploy: v.deploy, run: v.run, job: v.jobs.find(unfinished)?.id });
  });

  api.post("/api/reset", (c) => {
    clear(visitor(c));
    return c.json({ ok: true });
  });

  api.post("/api/deploy", async (c) => {
    const b = await body(c.req);
    const app = find(b.app);
    if (!app) return c.json({ error: "unknown app" }, 404);
    const v = visitor(c);
    const code = source(app.id);
    const findings = inspect(code);
    const risk = mainRisk(findings);
    const deploy: Deploy = { app: app.id, refused: risk === "forbidden", risk, findings };
    if (!deploy.refused) {
      const caller = c.req.header("x-forwarded-for")?.split(",")[0] ?? "local";
      deploy.sizing = await size(code, risk, findings.map((f) => f.text).join("; "), caller, b.useModel !== false, app.traffic);
    }
    v.deploy = deploy;
    v.run = undefined;
    return c.json(deploy);
  });

  api.post("/api/run", async (c) => {
    const b = await body(c.req);
    const app = find(b.app);
    if (!app) return c.json({ error: "unknown app" }, 404);
    const risk = mainRisk(inspect(source(app.id)));
    if (app.deployOnly || risk === "forbidden") return c.json({ error: "this app was refused at deploy and never runs" }, 403);
    const v = visitor(c);
    if (v.jobs.filter(unfinished).length >= MAX_UNFINISHED_PER_VISITOR)
      return c.json({ error: "You already have three runs going. Wait for one to finish." }, 409);
    const { limits, clamped } = clamp(b.limits ?? {}, ruleLimits(risk));
    const deploy = v.deploy;
    const job: Job<Run> = {
      id: randomUUID(),
      state: "waiting",
      live: {},
      work: async (live) => {
        const off = await load(app.id, app.traffic, null, runMs, (s) => (live.off = s));
        const on = await load(app.id, app.traffic, limits, runMs, (s) => (live.on = s));
        const run = { app: app.id, limits, clamped, off, on };
        // A newer deploy or a reset since the button was pressed must not get this result back.
        if (deploy && v.deploy === deploy) v.run = run;
        return run;
      },
    };
    if (!queue.add(job)) return c.json({ error: "Many people are testing right now. Try again in a minute." }, 409);
    v.run = undefined;
    v.jobs = [...v.jobs.filter(unfinished), ...v.jobs.filter((j) => !unfinished(j)).slice(-3), job];
    return c.json({ id: job.id }, 202);
  });

  api.get("/api/run/:id", (c) => {
    const job = visitors.find(getCookie(c, "visitor"))?.jobs.find((j) => j.id === c.req.param("id"));
    if (!job) return c.json({ error: LOST }, 404);
    if (job.state === "waiting") return c.json({ state: job.state, ahead: queue.ahead(job) });
    return c.json({ state: job.state, live: job.live, result: job.result });
  });

  // The script address changes with its content, so a cache cannot pair a new page with an old script.
  api.get("/", (c) => {
    const version = createHash("sha256").update(asset("app.js")).digest("hex").slice(0, 12);
    c.header("cache-control", "no-cache");
    return c.html(asset("index.html").replace("/app.js", `/app.js?v=${version}`));
  });
  api.get("/app.js", (c) => c.body(asset("app.js"), 200, { "content-type": "text/javascript", "cache-control": "no-cache" }));
  return api;
}

export const api = createApi();
