import { HttpError, Lab, summary } from "./store.js";

const NAME = /^[a-z0-9][a-z0-9-]{1,31}$/;
const MAX_JSON = 32 * 1024;
const MAX_LABS = 500;

export function createApp({ rate = { limit: 120, windowMs: 10000 } } = {}) {
  const labs = new Map();
  const buckets = new Map();

  const labFor = (name) => {
    if (!labs.has(name)) {
      if (labs.size >= MAX_LABS) labs.delete(labs.keys().next().value);
      labs.set(name, new Lab());
    }
    return labs.get(name);
  };

  function limited(key) {
    const now = Date.now();
    const b = buckets.get(key);
    if (!b || now - b.start >= rate.windowMs) {
      buckets.set(key, { start: now, n: 1 });
      return false;
    }
    b.n += 1;
    return b.n > rate.limit;
  }

  async function readJson(req) {
    const chunks = [];
    let size = 0;
    for await (const c of req) {
      size += c.length;
      if (size > MAX_JSON) throw new HttpError(413, "too_large", `request body over ${MAX_JSON} bytes`);
      chunks.push(c);
    }
    if (!size) return {};
    let v;
    try {
      v = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    } catch {
      throw new HttpError(400, "bad_json", "body is not valid JSON");
    }
    if (v === null || typeof v !== "object" || Array.isArray(v)) throw new HttpError(400, "bad_json", "body must be a JSON object");
    return Object.fromEntries(Object.entries(v).filter(([k]) => k !== "__proto__" && k !== "constructor" && k !== "prototype"));
  }

  function identity(req) {
    const lab = req.headers["x-lab"];
    const user = req.headers["x-user"];
    if (!lab || !user) throw new HttpError(401, "no_identity", "send X-Lab and X-User headers");
    if (!NAME.test(lab) || !NAME.test(user)) throw new HttpError(401, "bad_identity", "lab and user are 2-32 characters of a-z, 0-9, -");
    return { lab, user };
  }

  async function route(req, url) {
    const m = req.method;
    const p = url.pathname;
    if (p === "/health") return [200, { ok: true }];
    if (!p.startsWith("/api/")) return null;
    const { lab: labName, user } = identity(req);
    if (limited(`${labName}/${user}`)) throw new HttpError(429, "rate_limited", "too many requests, slow down");
    const lab = labFor(labName);
    let match;
    if (p === "/api/entries" && m === "GET") {
      const limit = Math.min(Math.max(parseInt(url.searchParams.get("limit") ?? "20", 10) || 20, 1), 100);
      return [200, lab.page(limit, url.searchParams.get("cursor"))];
    }
    if (p === "/api/entries" && m === "POST") return [201, lab.create(user, await readJson(req))];
    if ((match = p.match(/^\/api\/entries\/([A-Za-z0-9-]+)$/))) {
      if (m === "GET") return [200, lab.get(match[1])];
      if (m === "PUT") {
        const body = await readJson(req);
        return [200, lab.revise(user, match[1], req.headers["if-match"], body.body)];
      }
    }
    if ((match = p.match(/^\/api\/entries\/([A-Za-z0-9-]+)\/sign$/)) && m === "POST") return [200, summary(lab.sign(user, match[1]))];
    if (p === "/api/audit" && m === "GET") return [200, { events: lab.audit.events }];
    if (p === "/api/audit/verify" && m === "GET") return [200, lab.audit.verify()];
    if (p === "/api/demo/tamper" && m === "POST") {
      const ev = lab.audit.events[0];
      if (!ev) throw new HttpError(409, "empty_log", "nothing to tamper with yet");
      ev.actor = "someone-else";
      return [200, { tampered: ev.seq, note: "demo-only: edits a stored audit row so verification can catch it" }];
    }
    throw new HttpError(404, "no_route", `${m} ${p}`);
  }

  return async function handler(req, res) {
    const send = (status, body, extra = {}) => {
      const text = JSON.stringify(body);
      res.writeHead(status, { "content-type": "application/json", "content-length": Buffer.byteLength(text), "x-content-type-options": "nosniff", "cache-control": "no-store", ...extra });
      res.end(text);
    };
    try {
      const url = new URL(req.url, "http://x");
      const out = await route(req, url);
      if (!out) return false;
      const [status, body] = out;
      send(status, body, body && body.version ? { etag: String(body.version) } : {});
      return true;
    } catch (e) {
      if (e instanceof HttpError) send(e.status, { error: e.code, message: e.message }, e.status === 429 ? { "retry-after": "10" } : {});
      else send(500, { error: "internal", message: "unexpected error" });
      return true;
    }
  };
}
