import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { pathToFileURL } from "node:url";
import { approve, backlogMarkdown, gate, itemProblems, localDraft, sequence, view, type Desk } from "./core.ts";
import { seed } from "./data.ts";
import { modelTitle } from "./model.ts";
import { page } from "./ui.ts";

function state(desk: Desk) {
  return {
    desk,
    plan: sequence(desk),
    gate: gate(desk),
    problems: Object.fromEntries(desk.items.map((i) => [i.id, itemProblems(desk, i)])),
    views: (["product", "growth", "delivery", "engineering"] as const).map((w) => view(desk, w)),
    markdown: backlogMarkdown(desk),
  };
}

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const c of req) {
    raw += c;
    if (raw.length > 100_000) throw new Error("too large");
  }
  return raw ? JSON.parse(raw) : {};
}

function send(res: ServerResponse, code: number, data: unknown, type = "application/json") {
  res.writeHead(code, { "content-type": `${type}; charset=utf-8`, "cache-control": "no-store" });
  res.end(typeof data === "string" ? data : JSON.stringify(data));
}

// The browser holds the desk, so the server keeps nothing between requests.
export async function act(b: Record<string, unknown>, visitor: string) {
  const desk = structuredClone((b.desk as Desk) ?? seed);
  let message = "";
  switch (b.action) {
    case "capacity":
      desk.capacity = Math.min(40, Math.max(1, Number(b.capacity) || desk.capacity));
      break;
    case "draft": {
      const note = String(b.note ?? "").trim().slice(0, 600);
      if (!note) return { ...state(desk), message: "write what you saw first" };
      const d = localDraft(note);
      const m = b.useModel ? await modelTitle(note, visitor) : null;
      const oid = `O${desk.observations.length + 1}`;
      const id = `PL-${Math.max(0, ...desk.items.filter((i) => i.id.startsWith("PL-")).map((i) => Number(i.id.slice(3)) || 0)) + 1}`;
      desk.observations.push({ id: oid, visit: "Added in this session", note });
      desk.items.push({ id, ...d, title: m?.title ?? d.title, evidence: [oid], deps: [] });
      message = `${id} drafted from ${oid} by ${m ? `a model (${m.source})` : b.useModel ? "local rules (model unavailable)" : "local rules, no network"}`;
      break;
    }
    case "drop":
      desk.items = desk.items.filter((i) => i.id !== b.id).map((i) => ({ ...i, deps: i.deps.filter((d) => d !== b.id) }));
      message = `${String(b.id)} stopped and removed`;
      break;
    case "approve":
      message = approve(desk, b.kind === "ATC" ? "ATC" : "ATO", b.by as Desk["approvals"][number]["by"]).reason;
      break;
    case "eval": {
      const cases = desk.observations.slice(0, 3).map((o) => localDraft(o.note));
      desk.evalOffline = cases.length === 3 && cases.every((c) => c.askedBy === "end_user" && c.title.length > 5);
      message = `disconnected evaluation: ${desk.evalOffline ? "passed" : "failed"} (3 observed cases drafted with no network call)`;
      break;
    }
    case "package":
      desk.packaged = true;
      message = "install package and runbook marked ready for Delivery";
      break;
    case "advance": {
      const g = gate(desk);
      if (g.next && !g.reasons.length) { desk.stage = g.next; message = `moved to ${g.next}`; }
      else message = g.next ? `${g.next} is blocked: see the reasons` : "already iterating";
      break;
    }
  }
  return { ...state(desk), message };
}

export const server = createServer(async (req, res) => {
  const path = (req.url ?? "/").split("?")[0];
  try {
    if (req.method === "GET" && path === "/health") return send(res, 200, { ok: true });
    if (req.method === "GET" && path === "/") return send(res, 200, page, "text/html");
    if (req.method === "GET" && path === "/api/state") return send(res, 200, state(structuredClone(seed)));
    if (req.method === "POST" && path === "/api/act")
      return send(res, 200, await act(await body(req), String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "")));
    send(res, 404, { error: "not found" });
  } catch {
    send(res, 400, { error: "bad request" });
  }
});

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) server.listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
