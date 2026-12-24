import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { randomUUID } from "node:crypto";
import { BAD, check, evals, gate, gatewayModel, runAgent, type Model } from "./agent.js";
import { ROLES, Refused, approve, buildBatch, cutover, decide, fresh, record, view, type Role, type Session } from "./store.js";
import { mcp } from "./mcp.js";
import type { AgencyId, Decision, Reason } from "./migrate.js";

const MAX_SESSIONS = 300;
const FILES: Record<string, [string, string]> = {
  "/": ["index.html", "text/html; charset=utf-8"],
  "/app.js": ["app.js", "text/javascript; charset=utf-8"],
  "/style.css": ["style.css", "text/css; charset=utf-8"],
};

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 20_000) throw new Refused("Request too large.", 413);
  }
  try {
    const value = JSON.parse(raw || "{}");
    if (value && typeof value === "object") return value as Record<string, unknown>;
  } catch { /* falls through to the refusal */ }
  throw new Refused("Body must be a JSON object.", 400);
}

export function app(model: Model | undefined = gatewayModel()) {
  const sessions = new Map<string, Session>();
  const session = (req: IncomingMessage, res: ServerResponse): [string, Session] => {
    let sid = /(?:^|; )sid=([\w-]{36})/.exec(req.headers.cookie ?? "")?.[1];
    let s = sid ? sessions.get(sid) : undefined;
    if (!sid || !s) {
      sid = randomUUID();
      s = fresh();
      if (sessions.size >= MAX_SESSIONS) sessions.delete(sessions.keys().next().value!);
      sessions.set(sid, s);
      res.setHeader("set-cookie", `sid=${sid}; Path=/; HttpOnly; SameSite=Lax`);
    }
    return [sid, s];
  };
  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "cache-control": "private, no-store" });
    res.end(JSON.stringify(body));
  };

  return createServer(async (req, res) => {
    try {
      const path = (req.url ?? "/").split("?")[0]!;
      if (path === "/health") return send(res, 200, { ok: true });
      const file = FILES[path];
      if (req.method === "GET" && file) {
        res.writeHead(200, { "content-type": file[1], "cache-control": "no-cache" });
        return res.end(readFileSync(new URL(`../../public/${file[0]}`, import.meta.url)));
      }
      if (path === "/mcp" && req.method === "POST") return send(res, 200, mcp(await readJson(req), {}));
      if (!path.startsWith("/api/")) return send(res, 404, { error: "Not found." });
      const [sid, s] = session(req, res);
      const asked = req.headers["x-role"];
      const role: Role = ROLES.includes(asked as Role) ? (asked as Role) : "billing";
      if (req.method === "GET" && path === "/api/state") return send(res, 200, view(s, role));
      if (req.method === "GET" && path === "/api/evals") return send(res, 200, { cases: evals(), bad: BAD });
      if (req.method !== "POST") return send(res, 404, { error: "Not found." });
      const body = await readJson(req);
      const visitId = String(body.visitId ?? "");
      if (path === "/api/agent") {
        if (role === "support-staff") throw new Refused("The support staff role cannot run the billing agent.", 403);
        const held = check(s.fixes).find((c) => c.visit.id === visitId && c.issues.length);
        if (!held) throw new Refused("That visit is not held.", 422);
        s.runs[visitId] = await runAgent(held, s.fixes, sid, model);
        record(s, role, `agent proposed ${s.runs[visitId].proposal.action} on ${visitId}`);
      } else if (path === "/api/approve") approve(s, role, visitId);
      else if (path === "/api/reject") {
        delete s.runs[visitId];
        record(s, role, `rejected the proposal on ${visitId.slice(0, 12)}`);
      } else if (path === "/api/batch") buildBatch(s, role);
      else if (path === "/api/decide") decide(s, role, body.agency as AgencyId, body.reason as Reason, body.decision as Decision);
      else if (path === "/api/cutover") cutover(s, role, body.agency as AgencyId, body.live === true);
      else if (path === "/api/bad") {
        const bad = BAD.find((b) => b.id === body.id);
        if (!bad) throw new Refused("Unknown case.", 422);
        const checks = gate(bad.proposal, s.fixes);
        record(s, role, `gate ${checks.every((c) => c.ok) ? "passed" : "refused"} test proposal ${bad.id}`);
        return send(res, 200, { proposal: bad.proposal, checks });
      } else if (path === "/api/reset") Object.assign(s, fresh());
      else return send(res, 404, { error: "Not found." });
      return send(res, 200, view(s, role));
    } catch (err) {
      if (err instanceof Refused) return send(res, err.status, { error: err.message });
      console.error(err);
      return send(res, 500, { error: "Something went wrong." });
    }
  });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const port = Number(process.env.PORT ?? 8080);
  app().listen(port, () => console.log(`visit-to-claim-desk on :${port}`));
}
