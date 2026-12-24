import { PlatformClient } from "../client.ts";
import type { CallerState } from "../control/live.ts";
import { env, gatewayUrls, onStop } from "../env.ts";
import { secretFor } from "../tokens.ts";
import { LAST_PR, programs, type Program, type Turn } from "./programs.ts";

/** The callers: every program is its own loop with its own key. They stop when nobody watches. */
const control = env("CONTROL_URL"), demoSecret = env("DEMO_SECRET"), gateways = Object.values(gatewayUrls());
interface Company { jobChanged: boolean; stop: boolean; states: Record<string, CallerState> }
const companies = new Map<string, Company>();
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function loop(org: string, company: Company, p: Program, i: number) {
  const keyId = `${org}.${p.key}`, client = new PlatformClient({ gateways, tokenUrl: `${control}/oauth/token`, keyId, secret: secretFor(demoSecret, keyId), agent: p.agent });
  const state: CallerState = (company.states[p.agent] = { calls: 0, failed: 0, lastError: null, via: null });
  const memory: Turn["memory"] = { n: p.key === "preview-bot" ? LAST_PR : 1 };
  await sleep(150 * i);
  while (!company.stop) {
    const started = Date.now();
    await p.run({
      memory, get jobChanged() { return company.jobChanged; },
      async send(op) {
        state.calls++;
        try {
          const r = await client.send(op), error = r.body.errors?.[0];
          state.via = r.via;
          if (error) { state.failed++; state.lastError = error.message; }
          return { ok: !error, data: r.body.data };
        } catch (e) { state.failed++; state.lastError = (e as Error).message; return { ok: false, data: null }; }
      },
    });
    await sleep(Math.max(200, p.live! * 1000 - (Date.now() - started)));
  }
}

let missedPolls = 0, running = true;
onStop(async () => { running = false; });
console.log("callers wait for somebody to watch");
while (running) {
  try {
    const r = await fetch(`${control}/internal/callers`, {
      method: "POST", headers: { "content-type": "application/json", "x-internal": env("INTERNAL_TOKEN") }, signal: AbortSignal.timeout(4000),
      body: JSON.stringify({ memoryMb: Math.round(process.memoryUsage.rss() / 1048576), orgs: Object.fromEntries([...companies].map(([org, c]) => [org, c.states])) }),
    });
    if (!r.ok) throw new Error(`control answered ${r.status}`);
    const { orgs } = (await r.json()) as { orgs: { org: string; jobChanged: boolean }[] };
    missedPolls = 0;
    for (const { org, jobChanged } of orgs) {
      let c = companies.get(org);
      if (!c) {
        companies.set(org, (c = { jobChanged, stop: false, states: {} }));
        programs.filter((p) => p.live !== null).forEach((p, i) => void loop(org, c!, p, i));
      }
      c.jobChanged = jobChanged;
    }
    for (const [org, c] of companies) if (!orgs.some((x) => x.org === org)) { c.stop = true; companies.delete(org); }
  } catch {
    // Control may be gone for a moment; pipelines do not stop because of that.
    if (++missedPolls > 120) { for (const c of companies.values()) c.stop = true; companies.clear(); }
  }
  await sleep(700);
}
