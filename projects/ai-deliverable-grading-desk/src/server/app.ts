import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { extname, join, normalize } from "node:path";
import { runChecks } from "../shared/checks.js";
import { problems, toRecord } from "../shared/review.js";
import { evaluate, parseCell, toCsv } from "../shared/sheet.js";
import { TASKS } from "../shared/tasks.js";
import type { FeedbackRecord, Submission } from "../shared/types.js";

const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".css": "text/css",
};
const MAX_BODY = 32_000;
const MAX_RECORDS = 200;

export function createApp(webDir: string) {
  let records: FeedbackRecord[] = [];
  let nextId = 1;

  const send = (res: ServerResponse, status: number, body: unknown, type = "application/json", headers = {}) => {
    res.writeHead(status, { "content-type": type, "x-content-type-options": "nosniff", ...headers });
    res.end(typeof body === "string" || Buffer.isBuffer(body) ? body : JSON.stringify(body));
  };

  const readBody = async (req: IncomingMessage): Promise<any> => {
    let text = "";
    for await (const chunk of req) {
      text += chunk;
      if (text.length > MAX_BODY) throw new Error("request too large");
    }
    return JSON.parse(text);
  };

  const task = (id: unknown) => TASKS.find((t) => t.id === id);

  return createServer(async (req, res) => {
    try {
      const url = new URL(req.url ?? "/", "http://local");
      const path = url.pathname;
      const get = req.method === "GET" || req.method === "HEAD";
      if (get && path === "/health") return send(res, 200, { status: "ok" });
      if (get && path === "/api/tasks") {
        return send(res, 200, TASKS.map((t) => ({ ...t, checks: runChecks(t) })));
      }
      const csv = /^\/api\/tasks\/([\w-]+)\/sheet\.csv$/.exec(path);
      if (get && csv) {
        const a = task(csv[1])?.artifact;
        if (a?.kind !== "spreadsheet") return send(res, 404, { error: "no spreadsheet for that task" });
        return send(res, 200, toCsv(a.rows), "text/csv; charset=utf-8", {
          "content-disposition": `attachment; filename="${csv[1]}.csv"`,
        });
      }
      if (get && path === "/api/records") return send(res, 200, records);
      if (get && path === "/api/records.jsonl") {
        return send(res, 200, records.map((r) => JSON.stringify(r) + "\n").join(""), "application/jsonl", {
          "content-disposition": 'attachment; filename="feedback.jsonl"',
        });
      }
      if (req.method === "POST" && path === "/api/try-fix") {
        const { taskId, cell, formula } = await readBody(req);
        const t = task(taskId);
        const at = parseCell(String(cell));
        const expected = t?.requirements.cells?.[String(cell)];
        if (t?.artifact.kind !== "spreadsheet" || !at || expected === undefined) {
          return send(res, 400, { error: "pick a cell that has a source value" });
        }
        const rows = t.artifact.rows.map((r) => [...r]);
        rows[at[0]]![at[1]] = String(formula);
        try {
          if (!String(formula).startsWith("=") || String(formula).length > 100) throw new Error("start with =");
          const value = Math.round(evaluate(rows, String(formula), new Set([String(cell)])) * 10) / 10;
          return send(res, 200, { value, expected, matches: Math.abs(value - expected) < 0.05 });
        } catch (e) {
          return send(res, 400, { error: (e as Error).message });
        }
      }
      if (req.method === "POST" && path === "/api/records") {
        const body = (await readBody(req)) as Submission;
        const t = task(body?.taskId);
        if (!t) return send(res, 404, { error: "unknown task" });
        const errors = problems(t, body);
        if (errors.length) return send(res, 422, { errors });
        const record = toRecord(t, body, nextId++);
        records = [...records, record].slice(-MAX_RECORDS);
        return send(res, 201, record);
      }
      if (req.method === "POST" && path === "/api/reset") {
        records = [];
        nextId = 1;
        return send(res, 200, { ok: true });
      }
      if (get && !path.startsWith("/api/")) {
        const file = join(webDir, normalize(path === "/" ? "index.html" : path));
        try {
          return send(res, 200, await readFile(file), TYPES[extname(file)] ?? "application/octet-stream");
        } catch {
          return send(res, 404, { error: "not found" });
        }
      }
      return send(res, 404, { error: "not found" });
    } catch {
      return send(res, 400, { error: "bad request" });
    }
  });
}
