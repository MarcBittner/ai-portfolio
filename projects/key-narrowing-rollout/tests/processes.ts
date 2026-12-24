import { spawn, type ChildProcess } from "node:child_process";
import { existsSync } from "node:fs";
import { createServer } from "node:net";
import { secretFor } from "../src/tokens.ts";
import { freshDatabase, seededDatabase, START_MS } from "./pg.ts";
import { until } from "./platform.ts";

const port = () => new Promise<number>((r) => { const s = createServer().listen(0, "127.0.0.1", () => { const { port: p } = s.address() as { port: number }; s.close(() => r(p)); }); });

export { START_MS };

/** The real processes, started the way the container starts them. */
export async function processes(which = ["callers"]) {
  if (!existsSync("dist/control.js")) throw new Error("run npm run build first");
  const db = await freshDatabase(await seededDatabase()), [c, a, b] = [await port(), await port(), await port()];
  const base = `http://127.0.0.1:${c}`, gateways = [`http://127.0.0.1:${a}`, `http://127.0.0.1:${b}`];
  const env = { ...process.env, DATABASE_URL: db.ownerUrl, PORT: String(c), CONTROL_URL: base, GATEWAY_A_URL: gateways[0], GATEWAY_B_URL: gateways[1], INTERNAL_TOKEN: "e2e", DEMO_SECRET: "e2e", REPORTS_KEPT: "20" };
  let cookie = "";
  const running: Record<string, ChildProcess> = {};
  const start = (name: string, more: NodeJS.ProcessEnv = {}) => {
    running[name] = spawn("node", [`dist/${name.split(" ")[0]}.js`], { env: { ...env, ...more }, stdio: ["ignore", "ignore", "inherit"] });
  };
  const api = async (path: string, body?: unknown, method = body ? "POST" : "GET") => {
    const r = await fetch(`${base}${path}`, { method, headers: { cookie, ...(body ? { "content-type": "application/json" } : {}) }, ...(body ? { body: JSON.stringify(body) } : {}) });
    const set = r.headers.get("set-cookie");
    if (set) cookie = set.split(";")[0]!;
    return { status: r.status, body: r.headers.get("content-type")?.includes("json") ? ((await r.json()) as any) : await r.text() };
  };
  const key = async (name: string) => (await api(`/api/keys/${name}`)).body;
  const org = () => cookie.slice(4);
  const direct = async (gateway: string, name: string, query: string) => {
    const id = `${org()}.${name}`;
    const r = await fetch(`${gateway}/graphql`, { method: "POST", headers: { "content-type": "application/json", "x-api-key": `${id}.${secretFor("e2e", id)}` }, body: JSON.stringify({ query }) });
    return { status: r.status, body: (await r.json()) as any };
  };

  const stop = async () => { for (const p of Object.values(running)) p.kill("SIGKILL"); await db.drop(); };
  try {
    start("control");
    await until(async () => (await fetch(`${base}/health`).catch(() => null))?.ok, 60_000, "control is up");
    start("gateway A", { GATEWAY: "A" }); start("gateway B", { GATEWAY: "B" });
    for (const p of which) start(p);
    for (const g of gateways) await until(async () => (await fetch(`${g}/health`).catch(() => null))?.ok, 20_000, "gateway is up");
  } catch (e) { await stop(); throw e; }
  return { db, base, api, key, org, direct, gateways, running, stop };
}
