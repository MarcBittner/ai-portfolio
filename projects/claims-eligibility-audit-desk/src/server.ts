import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { list, verify } from "./audit";
import { Action } from "./migration";
import { CAN, MIN_REASON, maskDob, maskName, parseRole, Role } from "./policy";
import { REPORTS, run, runSandboxed } from "./reports";
import { Session } from "./session";
import { AGENT_PROPOSALS, reviewSql } from "./sqlgate";

const PUBLIC = join(__dirname, "..", "..", "public");
const sessions = new Map<string, Session>();

function sessionFor(req: IncomingMessage): Session {
  const id = String(req.headers["x-session"] ?? "anon").slice(0, 40);
  const now = Date.now();
  for (const [k, s] of sessions) if (now - s.touched > 30 * 60_000) { s.close(); sessions.delete(k); }
  if (sessions.size >= 60 && !sessions.has(id)) {
    const oldest = sessions.keys().next().value as string;
    sessions.get(oldest)?.close();
    sessions.delete(oldest);
  }
  let s = sessions.get(id);
  if (!s) { s = new Session(); sessions.set(id, s); }
  s.touched = now;
  return s;
}

const send = (res: ServerResponse, code: number, body: unknown) => {
  res.writeHead(code, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
};

async function readBody(req: IncomingMessage): Promise<Record<string, unknown>> {
  let s = "";
  for await (const c of req) { s += c; if (s.length > 20_000) throw new Error("body too large"); }
  return s ? (JSON.parse(s) as Record<string, unknown>) : {};
}

interface Who { role: Role; actor: string }
function who(req: IncomingMessage): Who | undefined {
  const role = parseRole(req.headers["x-role"]);
  if (!role) return undefined;
  const actor = String(req.headers["x-actor"] ?? role).replace(/[^\w .-]/g, "").slice(0, 30) || role;
  return { role, actor };
}

const money = (c: number) => (c / 100).toFixed(2);

function claimRows(s: Session, q: URLSearchParams, w: Who) {
  const like = q.get("q")?.trim();
  const rows = s.db
    .prepare(
      `SELECT c.id, c.claim_ref, c.dos, c.cpt, c.billed_cents, c.allowed_cents, c.paid_cents, m.id AS member_id, m.name, m.dob,
        EXISTS (SELECT 1 FROM eligibility e WHERE e.member_id = m.id AND c.dos BETWEEN e.start_date AND e.end_date) AS eligible
       FROM claims c JOIN members m ON m.id = c.member_id ${like ? "WHERE c.claim_ref LIKE ? OR c.cpt = ?" : ""} ORDER BY c.dos DESC LIMIT 25`,
    )
    .all(...(like ? [`%${like}%`, like] : [])) as Record<string, unknown>[];
  return rows.map((r) => ({
    id: r.id, claim_ref: r.claim_ref, dos: r.dos, cpt: r.cpt, paid: money(Number(r.paid_cents)), eligible: Boolean(r.eligible),
    patient: maskName(String(r.name)), born: maskDob(String(r.dob)), revealable: CAN[w.role].reveal,
  }));
}

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "claims-eligibility-audit-desk" });
    if (url.pathname.startsWith("/api/")) {
      const s = sessionFor(req);
      const w = who(req);
      if (url.pathname === "/api/reset" && req.method === "POST") {
        const id = String(req.headers["x-session"] ?? "anon").slice(0, 40);
        s.close();
        sessions.delete(id);
        return send(res, 200, { ok: true });
      }
      if (!w) return send(res, 401, { error: "choose a role" });
      const p = url.pathname;

      if (p === "/api/claims" && req.method === "GET") return send(res, 200, { claims: claimRows(s, url.searchParams, w) });

      if (p === "/api/reveal" && req.method === "POST") {
        const b = await readBody(req);
        const id = Number(b.claimId);
        const reason = String(b.reason ?? "").trim();
        const row = s.db.prepare("SELECT c.claim_ref, m.name, m.dob FROM claims c JOIN members m ON m.id = c.member_id WHERE c.id = ?").get(id) as { claim_ref: string; name: string; dob: string } | undefined;
        if (!row) return send(res, 404, { error: "no such claim" });
        if (!CAN[w.role].reveal) {
          s.audit(w.actor, w.role, "reveal.denied", row.claim_ref, "role may not see unmasked PHI");
          return send(res, 403, { error: `${w.role} may not reveal PHI. The attempt is in the audit trail.` });
        }
        if (reason.length < MIN_REASON) return send(res, 400, { error: `give a reason of at least ${MIN_REASON} characters` });
        s.audit(w.actor, w.role, "reveal", row.claim_ref, reason.slice(0, 120));
        s.noteReveal(w.actor);
        return send(res, 200, { name: row.name, dob: row.dob, alerts: s.alerts });
      }

      if (p === "/api/reports" && req.method === "GET") return send(res, 200, { reports: REPORTS.map(({ id, title, why }) => ({ id, title, why })), proposals: AGENT_PROPOSALS });
      if (p === "/api/reports/run" && req.method === "POST") {
        const b = await readBody(req);
        const rep = REPORTS.find((r) => r.id === b.id);
        if (!rep) return send(res, 400, { error: "unknown report" });
        s.audit(w.actor, w.role, "report.run", rep.id, "");
        return send(res, 200, { sql: rep.sql, ...run(s.db, rep.sql) });
      }
      if (p === "/api/sql" && req.method === "POST") {
        const b = await readBody(req);
        const sql = String(b.sql ?? "").slice(0, 2000);
        if (!CAN[w.role].sql) return send(res, 403, { error: `${w.role} has no ad hoc SQL access` });
        const gate = reviewSql(sql);
        s.audit(w.actor, w.role, gate.ok ? "sql.run" : "sql.blocked", "ad-hoc", sql.slice(0, 120));
        if (!gate.ok) return send(res, 422, { gate });
        try {
          return send(res, 200, { gate, ...runSandboxed(s.db, sql) });
        } catch (e) {
          return send(res, 400, { gate, error: (e as Error).message });
        }
      }

      if (p === "/api/migration" && req.method === "GET") return send(res, 200, { ...s.migration.status(), unmatchedList: s.migration.unmatched() });
      if (p === "/api/migration/step" && req.method === "POST") {
        if (!CAN[w.role].migrate) return send(res, 403, { error: `${w.role} may not run migrations` });
        const b = await readBody(req);
        try {
          const msg = s.migration.step(String(b.action) as Action);
          s.audit(w.actor, w.role, "migration." + b.action, "members.plan", msg.slice(0, 120));
          return send(res, 200, { message: msg, ...s.migration.status(), unmatchedList: s.migration.unmatched() });
        } catch (e) {
          s.audit(w.actor, w.role, "migration.refused", "members.plan", (e as Error).message.slice(0, 120));
          return send(res, 409, { error: (e as Error).message });
        }
      }

      if (p === "/api/audit" && req.method === "GET") {
        if (!CAN[w.role].auditLog) return send(res, 403, { error: `${w.role} may not read the audit trail` });
        const rows = list(s.db);
        return send(res, 200, { rows: rows.slice(-40).reverse(), total: rows.length, chain: verify(rows), alerts: s.alerts });
      }
      if (p === "/api/audit/tamper" && req.method === "POST") {
        if (!CAN[w.role].auditLog) return send(res, 403, { error: "only the auditor runs this check" });
        s.audit(w.actor, w.role, "audit.tamper-check", "audit", "attempt to edit row 1");
        try {
          s.db.exec("UPDATE audit SET detail = 'edited' WHERE seq = 1");
          return send(res, 200, { refused: false });
        } catch (e) {
          return send(res, 200, { refused: true, message: (e as Error).message });
        }
      }
      return send(res, 404, { error: "not found" });
    }
    const file = url.pathname === "/" ? "index.html" : url.pathname.slice(1);
    const path = join(PUBLIC, file);
    if (!path.startsWith(PUBLIC) || !existsSync(path)) { res.writeHead(404); return res.end("not found"); }
    const types: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css" };
    res.writeHead(200, { "content-type": types[extname(path)] ?? "text/plain", "cache-control": "no-cache" });
    res.end(readFileSync(path));
  } catch (e) {
    send(res, 500, { error: (e as Error).message });
  }
}

if (require.main === module) {
  const port = Number(process.env.PORT ?? 8080);
  createServer(handle).listen(port, () => console.log(`listening on ${port}`));
}
