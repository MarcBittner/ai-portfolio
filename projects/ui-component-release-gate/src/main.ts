import { createServer, type IncomingMessage } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize } from "node:path";
import { Store, parseBeacon } from "./rum";

const ROOT = join(__dirname, "..");
const WEB = join(ROOT, "web");
const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".css": "text/css",
  ".json": "application/json",
};
const store = new Store();

function readBody(req: IncomingMessage): Promise<string> {
  return new Promise((resolve) => {
    let body = "";
    req.on("data", (c) => {
      if (body.length < 2000) body += c;
    });
    req.on("end", () => resolve(body));
  });
}

createServer(async (req, res) => {
  const t0 = process.hrtime.bigint();
  const url = new URL(req.url ?? "/", "http://x");
  const json = (code: number, data: unknown) =>
    res.writeHead(code, { "content-type": "application/json" }).end(JSON.stringify(data));

  if (url.pathname === "/health") return void res.writeHead(200).end("ok");
  if (url.pathname === "/api/rum" && req.method === "POST") {
    let beacon = null;
    try {
      beacon = parseBeacon(JSON.parse(await readBody(req)));
    } catch {
      beacon = null;
    }
    if (!beacon) return json(400, { error: "bad beacon" });
    store.add(beacon);
    return json(202, { ok: true });
  }
  if (url.pathname === "/api/rum/summary") return json(200, { rows: store.summary() });
  if (url.pathname === "/api/rum/reset" && req.method === "POST") {
    store.reset();
    return json(200, { ok: true });
  }
  if (url.pathname === "/api/build-report") {
    try {
      const data = await readFile(join(ROOT, "build-report.json"));
      return void res.writeHead(200, { "content-type": TYPES[".json"] }).end(data);
    } catch {
      return json(404, { error: "no build report" });
    }
  }
  if (url.pathname === "/api/slow") {
    const ms = Math.min(Number(url.searchParams.get("ms") ?? 0), 3000);
    await new Promise((r) => setTimeout(r, ms));
    return json(200, { waitedMs: ms });
  }

  const rel = normalize(url.pathname === "/" ? "/index.html" : url.pathname).replace(
    /^(\.\.[/\\])+/,
    "",
  );
  let file = rel;
  let data: Buffer;
  try {
    data = await readFile(join(WEB, rel));
  } catch {
    file = "/index.html";
    data = await readFile(join(WEB, file));
  }
  const ms = Number(process.hrtime.bigint() - t0) / 1e6;
  res
    .writeHead(200, {
      "content-type": TYPES[extname(file)] ?? "application/octet-stream",
      "server-timing": `app;dur=${ms.toFixed(2)}`,
      "cache-control": file.includes("/assets/")
        ? "public, max-age=31536000, immutable"
        : "no-cache",
    })
    .end(data);
}).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
