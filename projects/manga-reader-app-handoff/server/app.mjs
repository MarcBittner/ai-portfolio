import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize, sep } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const dist = join(root, "dist");
const chapter = JSON.parse(await readFile(join(root, "shared/chapter.json"), "utf8"));
const types = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

// Stands in for the partner team's chapter API; `mode` picks the way it misbehaves.
export function partnerResponse(mode) {
  if (mode === "error") return { status: 503, body: { error: "partner service unavailable" } };
  if (mode === "empty") return { status: 200, body: { ...chapter, pages: [] } };
  if (mode === "changed") {
    const pages = chapter.pages.map((p) => ({ ...p, panels: p.panels.map(({ alt, ...rest }) => ({ ...rest, altText: alt })) }));
    return { status: 200, body: { ...chapter, pages } };
  }
  return { status: 200, body: chapter, delay: mode === "slow" ? 2500 : 0 };
}

export function makeServer() {
  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://local");
    const json = (status, body) => {
      res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
      res.end(JSON.stringify(body));
    };
    if (url.pathname === "/health") return json(200, { ok: true });
    if (url.pathname === "/api/partner/chapter") {
      const { status, body, delay } = partnerResponse(url.searchParams.get("mode"));
      return void setTimeout(() => json(status, body), delay ?? 0);
    }
    const wanted = normalize(join(dist, url.pathname === "/" ? "index.html" : url.pathname));
    try {
      if (!wanted.startsWith(dist + sep)) throw new Error("outside dist");
      const data = await readFile(wanted);
      res.writeHead(200, { "content-type": types[extname(wanted)] ?? "application/octet-stream" });
      res.end(data);
    } catch {
      json(404, { error: "not found" });
    }
  });
}
