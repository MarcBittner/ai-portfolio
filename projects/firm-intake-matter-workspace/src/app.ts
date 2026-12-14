import { createServer, IncomingMessage, Server, ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import { join, normalize } from "node:path";
import { Db, openDb, seed } from "./db";
import { Chat, gatewayChat, SYSTEM } from "./llm";
import { conflictCheck, deadlineFor, engagementDraft, extractByRules, mergeModel } from "./rules";
import { Conflict, Deadline, Extracted, Role, Session } from "./types";

const MAX_TEXT = 4000;
const MAX_INTAKES = 60;
const PUBLIC = join(__dirname, "..", "public");
const MIME: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8" };

class HttpError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

function sessionOf(db: Db, req: IncomingMessage): Session {
  const token = /^Bearer (.+)$/.exec(req.headers.authorization ?? "")?.[1];
  const r = token && db.prepare("SELECT u.id AS uid, u.name AS uname, u.role AS role, t.id AS tid, t.name AS tname FROM users u JOIN tenants t ON t.id = u.tenant_id WHERE u.token = ?").get(token);
  if (!r) throw new HttpError(401, "sign in with a firm user token");
  return { tenantId: r.tid, tenantName: r.tname, userId: r.uid, userName: r.uname, role: r.role as Role };
}

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  let size = 0;
  const chunks: Buffer[] = [];
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 16_384) throw new HttpError(413, "request body too large");
    chunks.push(c as Buffer);
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString() || "{}");
  } catch {
    throw new HttpError(400, "body is not valid JSON");
  }
}

function intakeView(r: any) {
  return {
    id: r.id, status: r.status, engine: r.engine, text: r.text, matterId: r.matter_id, createdBy: r.created_by,
    extracted: JSON.parse(r.extracted) as Extracted, conflicts: JSON.parse(r.conflicts) as Conflict[],
    deadline: r.deadline ? (JSON.parse(r.deadline) as Deadline) : null, draft: r.draft,
  };
}

export function buildServer(chat: Chat = gatewayChat(), db: Db = openDb()): Server {
  seed(db);
  const audit = (s: Session, action: string, detail: string) =>
    db.prepare("INSERT INTO audit (tenant_id, user_name, action, detail, at) VALUES (?, ?, ?, ?, ?)").run(s.tenantId, s.userName, action, detail, new Date().toISOString());

  async function analyze(s: Session, text: string) {
    const rules = extractByRules(text);
    let x = rules;
    let engine = "built-in rules";
    try {
      const reply = await chat(SYSTEM, text, s.userId);
      x = mergeModel(rules, reply.text);
      engine = `model: ${reply.label}`;
    } catch (e) {
      engine = `built-in rules (${(e as Error).message})`;
    }
    const conflicts = conflictCheck(db, s.tenantId, x.client, x.adverse);
    const deadline = deadlineFor(x.matterType, x.incidentDate);
    const draft = engagementDraft(x, deadline, conflicts, s.tenantName);
    const count = db.prepare("SELECT COUNT(*) AS n FROM intakes WHERE tenant_id = ?").get(s.tenantId).n as number;
    if (count >= MAX_INTAKES) db.prepare("DELETE FROM intakes WHERE id IN (SELECT id FROM intakes WHERE tenant_id = ? AND status = 'draft' ORDER BY id LIMIT 10)").run(s.tenantId);
    const id = Number(db.prepare("INSERT INTO intakes (tenant_id, text, extracted, conflicts, deadline, draft, status, engine, created_by) VALUES (?, ?, ?, ?, ?, ?, 'draft', ?, ?) RETURNING id").get(
      s.tenantId, text, JSON.stringify(x), JSON.stringify(conflicts), deadline ? JSON.stringify(deadline) : null, draft, engine, s.userName,
    ).id);
    audit(s, "intake.analyzed", `intake ${id}, ${conflicts.length} conflict hit(s)`);
    return intakeView(db.prepare("SELECT * FROM intakes WHERE id = ? AND tenant_id = ?").get(id, s.tenantId));
  }

  function approve(s: Session, id: number, override: string) {
    if (s.role !== "partner") throw new HttpError(403, "only a partner can approve an engagement");
    const r = db.prepare("SELECT * FROM intakes WHERE id = ? AND tenant_id = ?").get(id, s.tenantId);
    if (!r) throw new HttpError(404, "intake not found");
    if (r.status !== "draft") throw new HttpError(409, "intake already decided");
    const view = intakeView(r);
    if (!view.extracted.client || !view.extracted.adverse || !view.extracted.matterType) throw new HttpError(422, "client, adverse party and matter type are all required");
    if (view.conflicts.length && override.trim().length < 10) throw new HttpError(409, "conflict hit: a written reason of at least 10 characters is required to proceed");
    const cid = `c-${Date.now().toString(36)}${id}`;
    const mid = `M-${3000 + id}`;
    db.prepare("INSERT INTO clients VALUES (?, ?, ?)").run(cid, s.tenantId, view.extracted.client);
    db.prepare("INSERT INTO matters VALUES (?, ?, ?, ?, ?, ?, 'open', ?, ?)").run(mid, s.tenantId, cid, `${view.extracted.client} v. ${view.extracted.adverse}`, view.extracted.matterType, view.extracted.adverse, view.deadline?.date ?? null, s.userName);
    db.prepare("UPDATE intakes SET status = 'approved', matter_id = ? WHERE id = ? AND tenant_id = ?").run(mid, id, s.tenantId);
    audit(s, view.conflicts.length ? "intake.approved.conflict-override" : "intake.approved", `intake ${id} -> ${mid}${view.conflicts.length ? `, reason: ${override.trim()}` : ""}`);
    return { matterId: mid };
  }

  async function route(req: IncomingMessage, url: URL): Promise<unknown> {
    const path = url.pathname;
    if (path === "/health") return { ok: true };
    if (path === "/api/firms" && req.method === "GET") {
      return db.prepare("SELECT t.name AS firm, u.name AS user, u.role AS role, u.token AS token FROM users u JOIN tenants t ON t.id = u.tenant_id ORDER BY u.id").all();
    }
    const s = sessionOf(db, req);
    if (path === "/api/me") return s;
    if (path === "/api/matters" && req.method === "GET") {
      return db.prepare("SELECT m.id, m.title, m.type, m.adverse, m.status, m.deadline, c.name AS client FROM matters m JOIN clients c ON c.id = m.client_id AND c.tenant_id = m.tenant_id WHERE m.tenant_id = ? ORDER BY m.id").all(s.tenantId);
    }
    const one = /^\/api\/matters\/([\w-]+)$/.exec(path);
    if (one && req.method === "GET") {
      const m = db.prepare("SELECT m.id, m.title, m.type, m.adverse, m.status, m.deadline, c.name AS client FROM matters m JOIN clients c ON c.id = m.client_id AND c.tenant_id = m.tenant_id WHERE m.id = ? AND m.tenant_id = ?").get(one[1], s.tenantId);
      if (!m) throw new HttpError(404, "matter not found");
      return m;
    }
    if (path === "/api/intakes" && req.method === "GET") return db.prepare("SELECT * FROM intakes WHERE tenant_id = ? ORDER BY id DESC LIMIT 20").all(s.tenantId).map(intakeView);
    if (path === "/api/intakes" && req.method === "POST") {
      const text = (await readJson(req)).text;
      if (typeof text !== "string" || text.trim().length < 20) throw new HttpError(400, "paste the prospective client's message (at least 20 characters)");
      if (text.length > MAX_TEXT) throw new HttpError(413, `message is over ${MAX_TEXT} characters`);
      return analyze(s, text);
    }
    const ap = /^\/api\/intakes\/(\d+)\/approve$/.exec(path);
    if (ap && req.method === "POST") {
      const body = await readJson(req);
      return approve(s, Number(ap[1]), typeof body.override === "string" ? body.override : "");
    }
    if (path === "/api/audit" && req.method === "GET") return db.prepare("SELECT user_name AS user, action, detail, at FROM audit WHERE tenant_id = ? ORDER BY id DESC LIMIT 25").all(s.tenantId);
    throw new HttpError(404, "no such route");
  }

  async function serveStatic(path: string, res: ServerResponse) {
    const rel = normalize(path === "/" ? "/index.html" : path).replace(/^(\.\.[/\\])+/, "");
    try {
      const body = await readFile(join(PUBLIC, rel));
      const ext = rel.slice(rel.lastIndexOf("."));
      res.writeHead(200, { "content-type": MIME[ext] ?? "application/octet-stream" }).end(body);
    } catch {
      res.writeHead(404, { "content-type": "application/json" }).end(JSON.stringify({ error: "not found" }));
    }
  }

  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
    if (!url.pathname.startsWith("/api/") && url.pathname !== "/health") return void (await serveStatic(url.pathname, res));
    try {
      const body = await route(req, url);
      res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify(body));
    } catch (e) {
      const status = e instanceof HttpError ? e.status : 500;
      if (status === 500) console.error(e);
      res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify({ error: status === 500 ? "internal error" : (e as Error).message }));
    }
  });
}
