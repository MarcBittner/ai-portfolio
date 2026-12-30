import { createServer, type IncomingMessage } from "node:http";
import { readFileSync, readdirSync } from "node:fs";
import { extname, join } from "node:path";
import { HeaderMap } from "@apollo/server";
import { parseBpmn } from "./bpmn.js";
import { Desk, ROLES, type Role } from "./desk.js";
import { graphqlServer } from "./graphql.js";

const root = process.env.APP_ROOT ?? process.cwd();
const live = parseBpmn(readFileSync(join(root, "process/loan-v7.bpmn"), "utf8"));
const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".bpmn": "application/xml" };
const webDir = join(root, "public");
const files = new Map(readdirSync(webDir).map((f) => ["/" + f, readFileSync(join(webDir, f))]));
files.set("/loan-v7.bpmn", readFileSync(join(root, "process/loan-v7.bpmn")));

const sessions = new Map<string, Desk>();
function desk(id: string, fresh: boolean): Desk {
  let d = fresh ? undefined : sessions.get(id);
  d ??= new Desk(structuredClone(live));
  sessions.delete(id);
  sessions.set(id, d);
  if (sessions.size > 300) sessions.delete(sessions.keys().next().value!);
  return d;
}

async function body(req: IncomingMessage): Promise<string> {
  let s = "";
  for await (const chunk of req) {
    s += chunk;
    if (s.length > 4096) throw new Error("too large");
  }
  return s;
}

const apollo = await graphqlServer();

createServer(async (req, res) => {
  const path = new URL(req.url ?? "/", "http://x").pathname;
  res.setHeader("x-content-type-options", "nosniff");
  try {
    if (path === "/health") return void res.end("ok");
    if (path === "/graphql" && req.method === "POST") {
      if (!String(req.headers["content-type"]).startsWith("application/json")) return void res.writeHead(415).end();
      const role = ROLES.includes(req.headers["x-role"] as Role) ? (req.headers["x-role"] as Role) : "applicant";
      const sid = /^[\w-]{8,64}$/.test(String(req.headers["x-session"])) ? String(req.headers["x-session"]) : "anonymous";
      let parsed: unknown;
      try { parsed = JSON.parse(await body(req)); } catch (e) { return void res.writeHead(400).end((e as Error).message); }
      if (Array.isArray(parsed)) return void res.writeHead(400).end("no batches");
      const d = desk(sid, req.headers["x-reset"] === "1");
      const out = await apollo.executeHTTPGraphQLRequest({
        httpGraphQLRequest: { method: "POST", headers: new HeaderMap([["content-type", "application/json"]]), search: "", body: parsed },
        context: async () => ({ desk: d, role }),
      });
      res.writeHead(out.status ?? 200, Object.fromEntries(out.headers));
      return void res.end(out.body.kind === "complete" ? out.body.string : "");
    }
    const file = path === "/" ? "/index.html" : path;
    const data = files.get(file);
    if (!data) return void res.writeHead(404).end("not found");
    res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" }).end(data);
  } catch (e) {
    console.error(e);
    if (!res.headersSent) res.writeHead(500);
    res.end("error");
  }
}).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
