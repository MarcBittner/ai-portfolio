import { readFile } from "node:fs/promises";
import type { IncomingMessage, ServerResponse } from "node:http";
import { extname, join, normalize } from "node:path";
import { decide, edit, newSession, startRequest, undo, type Decision, type Edit, type Result, type Session } from "../domain/session";
import { evals, meta, runSample, view, type Evals } from "./view";

const MAX_SESSIONS = 300;
const MAX_LINES = 200;
const MAX_BODY = 4000;
const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
};

type Body = Record<string, unknown>;
type Handler = (s: Session, body: Body) => Result | void;

const bad = (error: string): Result => ({ ok: false, status: 422, error });
const isInt = (v: unknown): v is number => Number.isInteger(v);
const isIds = (v: unknown): v is number[] => Array.isArray(v) && v.length <= 24 && v.every(isInt);
const who = (b: Body) => (typeof b.who === "string" ? b.who : "lead");

export const POSTS: Record<string, Handler> = {
  "/api/run": (s, b) => {
    const request = typeof b.sample === "string" && typeof b.sentence === "boolean" ? runSample(b.sample, b.sentence) : null;
    if (!request) return bad("There is no recorded answer for that request.");
    if (s.record.length > MAX_LINES) return bad("The record is full. Press Reset sample data to start again.");
    startRequest(s, request);
  },
  "/api/decide": (s, b) => {
    if (!isInt(b.proposalId) || typeof b.yes !== "boolean" || !isIds(b.with) || typeof b.versions !== "object" || !b.versions) {
      return bad("That decision is not complete.");
    }
    return decide(s, { ...(b as unknown as Decision), who: who(b) });
  },
  "/api/edit": (s, b) => {
    if (!isInt(b.itemId) || !["price", "fabric", "month"].includes(b.field as string)
      || !["string", "number"].includes(typeof b.to) || String(b.to).length > 40 || !isInt(b.version)) {
      return bad("That change is not complete.");
    }
    if (s.record.length > MAX_LINES) return bad("The record is full. Press Reset sample data to start again.");
    return edit(s, { ...(b as unknown as Edit), who: who(b) });
  },
  "/api/undo": (s, b) => undo(s, who(b)),
  "/api/reset": (s) => { Object.assign(s, newSession()); },
};
export const GETS = ["/health", "/api/meta", "/api/view", "/api/evals"];

export function createApp(webDir: string) {
  const sessions = new Map<string, Session>();
  let table: Evals | null = null;

  function session(req: IncomingMessage): Session {
    const id = String(req.headers["x-session"] ?? "");
    const key = /^[a-z0-9-]{16,64}$/i.test(id) ? id : "";
    const found = sessions.get(key);
    if (found) sessions.delete(key);
    const s = found ?? newSession();
    if (key) {
      sessions.set(key, s);
      if (sessions.size > MAX_SESSIONS) sessions.delete(sessions.keys().next().value!);
    }
    return s;
  }

  const json = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
    res.end(JSON.stringify(body));
  };

  async function body(req: IncomingMessage): Promise<Body | null> {
    let text = "";
    for await (const chunk of req) {
      text += chunk;
      if (text.length > MAX_BODY) return null;
    }
    try {
      const value = JSON.parse(text || "{}");
      return value && typeof value === "object" && !Array.isArray(value) ? value : null;
    } catch {
      return null;
    }
  }

  return async (req: IncomingMessage, res: ServerResponse) => {
    try {
      const path = (req.url ?? "/").split("?")[0];
      if (req.method === "POST") {
        if (!Object.hasOwn(POSTS, path)) return json(res, 404, { error: "Not found." });
        if (!req.headers["x-session"]) return json(res, 422, { error: "The page did not say which visit this is." });
        const input = await body(req);
        if (!input) return json(res, 422, { error: "That could not be read." });
        // Everything from here to the answer runs without a pause, so two presses cannot both pass.
        const s = session(req);
        const result = POSTS[path](s, input);
        if (result && !result.ok) return json(res, result.status, { error: result.error, view: view(s) });
        return json(res, 200, view(s));
      }
      if (req.method !== "GET" && req.method !== "HEAD") return json(res, 404, { error: "Not found." });
      if (path === "/health") return json(res, 200, { ok: true });
      if (path === "/api/meta") return json(res, 200, meta());
      if (path === "/api/view") return json(res, 200, view(session(req)));
      if (path === "/api/evals") return json(res, 200, (table ??= evals()));
      if (path.startsWith("/api/")) return json(res, 404, { error: "Not found." });
      const file = normalize(path === "/" ? "/index.html" : path);
      const data = await readFile(join(webDir, file)).catch(() => null);
      if (!data) return json(res, 404, { error: "Not found." });
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
      res.end(data);
    } catch (e) {
      console.error(e);
      if (!res.headersSent) json(res, 500, { error: "Something went wrong. Press Reset sample data." });
    }
  };
}
