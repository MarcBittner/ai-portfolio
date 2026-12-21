import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";
import { USERS, issueToken, verifyToken } from "./auth.js";
import { createStore, STATUSES, PRIORITIES } from "./store.js";

const PUBLIC = join(fileURLToPath(new URL(".", import.meta.url)), "..", "public");
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json" };

export const CONTRACT = {
  "POST /api/token": "body {user}; returns a signed bearer token (stand-in for an identity provider)",
  "GET /api/requests": "query status, q, page, size; any signed-in user",
  "POST /api/requests": "body {title, detail?, priority?, needsSecurity?}; header Idempotency-Key makes retries safe",
  "GET /api/requests/:id": "one request with its history",
  "PATCH /api/requests/:id": "body {status}; engineers and security reviewers; security-flagged requests need a security reviewer to approve",
  "GET /api/contract": "this document",
};

const send = (res, code, body, extra = {}) => {
  res.writeHead(code, { "content-type": "application/json", "cache-control": "no-store", ...extra });
  res.end(JSON.stringify(body));
};

async function readJson(req) {
  let n = 0;
  const chunks = [];
  for await (const c of req) {
    n += c.length;
    if (n > 16_384) throw Object.assign(new Error("body too large"), { code: 413 });
    chunks.push(c);
  }
  if (!n) return {};
  try {
    return JSON.parse(Buffer.concat(chunks).toString());
  } catch {
    throw Object.assign(new Error("body is not valid JSON"), { code: 400 });
  }
}

export function createApp(store = createStore()) {
  return createServer(async (req, res) => {
    const url = new URL(req.url, "http://x");
    const path = url.pathname;
    try {
      if (path === "/health") return send(res, 200, { ok: true });
      if (!path.startsWith("/api/")) return serveStatic(path, res);

      if (req.method === "POST" && path === "/api/token") {
        const { user } = await readJson(req);
        const token = issueToken(user);
        return token ? send(res, 200, { token, user: USERS[user] }) : send(res, 400, { error: `user must be one of ${Object.keys(USERS).join(", ")}` });
      }
      if (req.method === "GET" && path === "/api/contract") return send(res, 200, { contract: CONTRACT, statuses: STATUSES, priorities: PRIORITIES, users: USERS });

      const auth = verifyToken(req.headers.authorization);
      if (auth.error) return send(res, 401, { error: auth.error }, { "www-authenticate": "Bearer" });
      const { sub, role } = auth.claims;

      if (path === "/api/requests" && req.method === "GET") {
        const page = Math.max(1, Number(url.searchParams.get("page")) || 1);
        const size = Math.min(50, Math.max(1, Number(url.searchParams.get("size")) || 10));
        return send(res, 200, store.list({ status: url.searchParams.get("status") || "", q: url.searchParams.get("q") || "", page, size }));
      }
      if (path === "/api/requests" && req.method === "POST") {
        const r = store.create(await readJson(req), sub, req.headers["idempotency-key"]);
        if (r.errors) return send(res, 422, { error: "invalid request", fields: r.errors });
        return send(res, r.replay ? 200 : 201, r.item, { "idempotent-replay": String(r.replay) });
      }
      const m = /^\/api\/requests\/(RQ-\d+)$/.exec(path);
      if (m && req.method === "GET") {
        const item = store.get(m[1]);
        return item ? send(res, 200, item) : send(res, 404, { error: "no such request" });
      }
      if (m && req.method === "PATCH") {
        const { status } = await readJson(req);
        const r = store.transition(m[1], status, sub, role);
        return r.error ? send(res, r.status, { error: r.error }) : send(res, 200, r.item);
      }
      return send(res, 404, { error: "no such route" });
    } catch (e) {
      return send(res, e.code === 400 || e.code === 413 ? e.code : 500, { error: e.code ? e.message : "server error" });
    }
  });
}

async function serveStatic(path, res) {
  const rel = normalize(path === "/" ? "/index.html" : path).replace(/^(\.\.[/\\])+/, "");
  try {
    const body = await readFile(join(PUBLIC, rel));
    res.writeHead(200, { "content-type": TYPES[extname(rel)] || "application/octet-stream" });
    res.end(body);
  } catch {
    res.writeHead(404, { "content-type": "text/plain" });
    res.end("not found");
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT) || 8080;
  createApp().listen(port, () => console.log(`listening on ${port}`));
}
