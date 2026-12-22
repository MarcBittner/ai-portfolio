import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { parseStoryboard } from "./storyboard.js";
import { checkAccessibility } from "./check.js";
import { buildPackage } from "./package.js";
import { zip } from "./zip.js";

const read = (name) => readFileSync(new URL(`../public/${name}`, import.meta.url));
const STATIC = {
  "/": ["index.html", "text/html"],
  "/app.js": ["app.js", "text/javascript"],
  "/lms.js": ["lms.js", "text/javascript"],
  "/app.css": ["app.css", "text/css"],
  "/sample.txt": ["sample.txt", "text/plain"],
};
const LIMIT = 64 * 1024;

export function build(source) {
  const { module, problems } = parseStoryboard(source);
  if (problems.length) return { problems, checks: [], ready: false };
  const checks = checkAccessibility(module);
  const files = buildPackage(module);
  return { problems, checks, ready: checks.every((c) => c.passed), module, files };
}

function send(res, status, type, body, headers = {}) {
  res.writeHead(status, { "content-type": `${type}; charset=utf-8`, "x-content-type-options": "nosniff", ...headers });
  res.end(body);
}

const json = (res, status, value) => send(res, status, "application/json", JSON.stringify(value));

async function body(req) {
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > LIMIT) throw new RangeError("storyboard is over 64 KB");
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString("utf8");
}

export async function handle(req, res) {
  const path = new URL(req.url, "http://localhost").pathname;
  if (req.method === "GET" && path === "/health") return json(res, 200, { status: "ok" });
  if (req.method === "GET" && STATIC[path]) return send(res, 200, STATIC[path][1], read(STATIC[path][0]));
  if (req.method === "POST" && (path === "/api/build" || path === "/api/package")) {
    let result;
    try {
      result = build(await body(req));
    } catch (error) {
      if (!(error instanceof RangeError)) throw error;
      return json(res, 413, { error: error.message });
    }
    if (path === "/api/build") return json(res, 200, result);
    if (!result.ready) return json(res, 422, { error: "fix the failed checks before packaging", ...result, files: undefined });
    return send(res, 200, "application/zip", zip(result.files), { "content-disposition": 'attachment; filename="module-scorm.zip"' });
  }
  json(res, 404, { error: "not found" });
}

export const server = () =>
  createServer((req, res) =>
    handle(req, res).catch((error) => {
      console.error(error);
      json(res, 500, { error: "internal error" });
    }));

if (process.argv[1]?.endsWith("server.js")) server().listen(process.env.PORT || 8080, "0.0.0.0");
