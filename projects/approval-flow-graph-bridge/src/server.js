import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";
import { createGraph } from "./graph.js";
import { createEngine } from "./engine.js";
import { makeGraphCall } from "./client.js";
import { issueToken, sign, verify } from "./jwt.js";
import { FLOWS, PEOPLE } from "./flows.js";

const PORT = Number(process.env.PORT || 8080);
const PUBLIC = join(fileURLToPath(new URL(".", import.meta.url)), "..", "public");
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

const graph = createGraph();
const clients = new Set();
const push = (event, data) => { for (const c of clients) c.write(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`); };

const transport = async (method, path, headers, body) => {
  const r = await fetch(`http://127.0.0.1:${PORT}${path}`, { method, headers: { "content-type": "application/json", ...headers }, body: body ? JSON.stringify(body) : undefined });
  return { status: r.status, body: await r.json().catch(() => null) };
};
const engine = createEngine({ graphCall: makeGraphCall(transport), onChange: (run) => push("run", run) });

const snapshot = () => ({ clock: engine.state.clock, runs: engine.runs, messages: graph.messages, items: graph.items });

async function readJson(req) {
  let raw = "";
  for await (const chunk of req) { raw += chunk; if (raw.length > 20_000) throw new Error("body too large"); }
  return raw ? JSON.parse(raw) : {};
}

function send(res, status, body) {
  res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
  res.end(JSON.stringify(body));
}

async function route(req, res) {
  const url = new URL(req.url, "http://x");
  const path = url.pathname;
  if (path === "/health") return send(res, 200, { ok: true });
  if (path === "/api/events") {
    res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-store", connection: "keep-alive" });
    res.write(": ok\n\n");
    clients.add(res);
    req.on("close", () => clients.delete(res));
    return;
  }
  if (path === "/auth/token" && req.method === "POST") {
    const r = issueToken(await readJson(req));
    return send(res, r.error ? 400 : 200, r);
  }
  if (path.startsWith("/graph/")) {
    const body = req.method === "POST" ? await readJson(req) : null;
    const r = graph.handle(req, path, body);
    if (r.event) push(r.event, r.body);
    return send(res, r.status, r.body);
  }
  if (path === "/api/meta") return send(res, 200, { flows: Object.values(FLOWS).map(({ id, name, form }) => ({ id, name, form })), people: PEOPLE });
  if (path === "/api/flow") return send(res, 200, FLOWS[url.searchParams.get("id")] || null);
  if (path === "/api/state") return send(res, 200, snapshot());
  if (path === "/api/requests" && req.method === "POST") {
    const b = await readJson(req);
    const r = await engine.start(b.flow, b);
    return r.error ? send(res, 422, { error: r.error }) : send(res, 201, r.run);
  }
  let m;
  if ((m = /^\/api\/runs\/([\w-]+)\/decision$/.exec(path)) && req.method === "POST") {
    const b = await readJson(req);
    if (!["approve", "reject"].includes(b.decision)) return send(res, 422, { error: "decision must be approve or reject" });
    const r = await engine.decide(m[1], b.decision, b.by);
    return send(res, r.status, r.error ? { error: r.error } : r.run);
  }
  if (path === "/api/clock/advance" && req.method === "POST") {
    const b = await readJson(req);
    const hours = Number(b.hours);
    if (!(hours > 0 && hours <= 240)) return send(res, 422, { error: "hours must be between 1 and 240" });
    await engine.tick(hours);
    return send(res, 200, snapshot());
  }
  if (path === "/api/probe" && req.method === "POST") {
    const b = await readJson(req);
    const kind = b.kind;
    let token;
    if (kind === "no-token") token = "";
    else if (kind === "tampered") token = sign({ azp: "flow-runtime", scp: "Sites.ReadWrite.All" }).replace(/.$/, (c) => (c === "A" ? "B" : "A"));
    else if (kind === "expired") token = sign({ azp: "flow-runtime", scp: "ChatMessage.Send" }, Math.floor(Date.now() / 1000) - 3600, 60);
    else if (kind === "wrong-scope") token = sign({ azp: "flow-runtime", scp: "Sites.ReadWrite.All" });
    else return send(res, 422, { error: "unknown probe" });
    const r = await transport("POST", "/graph/v1.0/teams/demo-team/channels/managers/messages", token ? { authorization: `Bearer ${token}` } : {}, { body: { content: "probe" } });
    return send(res, 200, { kind, status: r.status, body: r.body, claims: token ? verify(token).claims || null : null });
  }
  if (path === "/api/reset" && req.method === "POST") {
    engine.reset();
    graph.reset();
    push("reset", {});
    return send(res, 200, snapshot());
  }
  if (req.method !== "GET") return send(res, 404, { error: "not found" });
  const file = path === "/" ? "/index.html" : path;
  const full = normalize(join(PUBLIC, file));
  if (!full.startsWith(PUBLIC)) return send(res, 404, { error: "not found" });
  try {
    const data = await readFile(full);
    res.writeHead(200, { "content-type": TYPES[extname(full)] || "application/octet-stream" });
    res.end(data);
  } catch {
    send(res, 404, { error: "not found" });
  }
}

createServer((req, res) => {
  route(req, res).catch((e) => send(res, e instanceof SyntaxError ? 400 : 500, { error: e instanceof SyntaxError ? "invalid JSON" : "server error" }));
}).listen(PORT, () => console.log(`listening on ${PORT}`));
