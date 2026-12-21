import { createServer } from "node:http";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";

const root = fileURLToPath(new URL("..", import.meta.url));

async function withApp(opts, fn) {
  const server = createServer(createApp(opts));
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const base = `http://127.0.0.1:${server.address().port}`;
  const call = async (method, path, { lab = "probe-lab", user = "alice", headers = {}, body, raw } = {}) => {
    const h = { ...(lab ? { "x-lab": lab } : {}), ...(user ? { "x-user": user } : {}), ...headers };
    if (body !== undefined || raw !== undefined) h["content-type"] = "application/json";
    const res = await fetch(base + path, { method, headers: h, body: raw ?? (body === undefined ? undefined : JSON.stringify(body)) });
    return { status: res.status, json: await res.json().catch(() => null) };
  };
  try {
    return await fn(call);
  } finally {
    server.close();
  }
}

export const PROBES = [
  ["No identity headers are refused", async (c) => (await c("GET", "/api/entries", { lab: null, user: null })).status === 401],
  ["Lab name with path or script characters is refused", async (c) => (await c("GET", "/api/entries", { lab: "../etc" })).status === 401],
  ["A second lab cannot read the first lab's entry", async (c) => {
    const e = (await c("POST", "/api/entries", { lab: "lab-one", body: { title: "t", body: "b" } })).json;
    return (await c("GET", `/api/entries/${e.id}`, { lab: "lab-two" })).status === 404;
  }],
  ["Stale edit is rejected instead of overwriting (409)", async (c) => {
    const e = (await c("POST", "/api/entries", { body: { title: "t", body: "v1" } })).json;
    await c("PUT", `/api/entries/${e.id}`, { headers: { "if-match": "1" }, body: { body: "v2" } });
    return (await c("PUT", `/api/entries/${e.id}`, { headers: { "if-match": "1" }, body: { body: "lost" } })).status === 409;
  }],
  ["Edit without a version is refused (428)", async (c) => {
    const e = (await c("POST", "/api/entries", { body: { title: "t", body: "b" } })).json;
    return (await c("PUT", `/api/entries/${e.id}`, { body: { body: "x" } })).status === 428;
  }],
  ["Author cannot witness their own entry", async (c) => {
    const e = (await c("POST", "/api/entries", { body: { title: "t", body: "b" } })).json;
    return (await c("POST", `/api/entries/${e.id}/sign`)).status === 403;
  }],
  ["A witnessed entry is locked (423)", async (c) => {
    const e = (await c("POST", "/api/entries", { body: { title: "t", body: "b" } })).json;
    await c("POST", `/api/entries/${e.id}/sign`, { user: "bob" });
    return (await c("PUT", `/api/entries/${e.id}`, { headers: { "if-match": "1" }, body: { body: "x" } })).status === 423;
  }],
  ["Oversized request body is cut off (413)", async (c) => (await c("POST", "/api/entries", { raw: JSON.stringify({ title: "t", body: "x".repeat(40000) }) })).status === 413],
  ["Malformed JSON is a 400, not a crash", async (c) => (await c("POST", "/api/entries", { raw: "{nope" })).status === 400],
  ["Prototype-pollution payload does not leak into later entries", async (c) => {
    await c("POST", "/api/entries", { raw: '{"title":"t","body":"b","__proto__":{"polluted":true}}' });
    const e = (await c("POST", "/api/entries", { body: { title: "t2", body: "b" } })).json;
    return e.polluted === undefined && ({}).polluted === undefined;
  }],
  ["Changing a stored audit row is detected by verification", async (c) => {
    await c("POST", "/api/entries", { lab: "audit-lab", body: { title: "t", body: "b" } });
    const before = (await c("GET", "/api/audit/verify", { lab: "audit-lab" })).json.ok;
    await c("POST", "/api/demo/tamper", { lab: "audit-lab" });
    const after = (await c("GET", "/api/audit/verify", { lab: "audit-lab" })).json;
    return before === true && after.ok === false && after.brokenAt === 1;
  }],
];

export async function runProbes() {
  const results = [];
  for (const [name, fn] of PROBES) {
    const t = performance.now();
    let pass = false;
    let note = "";
    try {
      pass = await withApp({}, fn);
    } catch (e) {
      note = String(e.message || e);
    }
    results.push({ name, pass, ms: Math.round(performance.now() - t), note });
  }
  const rl = await withApp({ rate: { limit: 5, windowMs: 10000 } }, async (c) => {
    let last = 0;
    for (let i = 0; i < 8; i++) last = (await c("GET", "/api/entries", { lab: "rl-lab" })).status;
    return last === 429;
  });
  results.push({ name: "Request flood from one user is throttled (429)", pass: rl, ms: 0, note: "" });
  return { passed: results.filter((r) => r.pass).length, total: results.length, results };
}

const pct = (a, q) => a[Math.min(a.length - 1, Math.floor(a.length * q))];

export async function runBench() {
  const out = [];
  for (const size of [1000, 10000]) {
    await withApp({ rate: { limit: 1e9, windowMs: 1000 } }, async (c) => {
      for (let i = 0; i < size; i++) await c("POST", "/api/entries", { lab: "bench", body: { title: `entry ${i}`, body: "x".repeat(200) } });
      const lat = [];
      const t0 = performance.now();
      let cursor = null;
      for (let i = 0; i < 300; i++) {
        const t = performance.now();
        const r = await c("GET", `/api/entries?limit=50${cursor ? `&cursor=${cursor}` : ""}`, { lab: "bench" });
        lat.push(performance.now() - t);
        cursor = r.json.next;
      }
      const wall = (performance.now() - t0) / 1000;
      lat.sort((a, b) => a - b);
      out.push({ entries: size, requests: lat.length, p50: +pct(lat, 0.5).toFixed(2), p95: +pct(lat, 0.95).toFixed(2), p99: +pct(lat, 0.99).toFixed(2), perSecond: Math.round(lat.length / wall) });
    });
  }
  return { rows: out };
}

let running = null;
export function runTests() {
  if (running) return running;
  running = new Promise((resolve) => {
    const p = spawn(process.execPath, ["--test", "tests/"], { cwd: root, env: { ...process.env, NODE_ENV: "test" } });
    let text = "";
    p.stdout.on("data", (d) => (text += d));
    p.stderr.on("data", (d) => (text += d));
    const timer = setTimeout(() => p.kill(), 60000);
    p.on("close", () => {
      clearTimeout(timer);
      const cases = [];
      for (const m of text.matchAll(/^\s*(not ok|ok) \d+ - (.+?)(?: # .*)?$/gm)) cases.push({ name: m[2], pass: m[1] === "ok" });
      resolve({ passed: cases.filter((c) => c.pass).length, total: cases.length, cases });
    });
  }).finally(() => {
    running = null;
  });
  return running;
}

export function attachReview() {
  return async (req, res) => {
    if (req.method !== "POST" || !req.url.startsWith("/review/")) return false;
    const fn = { "/review/tests": runTests, "/review/probes": runProbes, "/review/bench": runBench }[req.url];
    if (!fn) return false;
    const body = JSON.stringify(await fn());
    res.writeHead(200, { "content-type": "application/json", "cache-control": "no-store" });
    res.end(body);
    return true;
  };
}
