import { createReadStream, existsSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join, normalize } from "node:path";
import { connect } from "./db";
import { Desks } from "./desks";
import { api } from "./graphql";
import { gateway } from "./wording";

const web = process.env.WEB_DIR ?? "dist/web";
const types: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml" };
const MAX_BODY = 32 * 1024;

async function start() {
  const pool = connect(process.env.DATABASE_URL);
  const model = gateway();
  const desks = new Desks(pool, model);
  await desks.clear();
  const graphql = api(desks, model !== null);

  createServer((req, res) => {
    res.setHeader("X-Content-Type-Options", "nosniff");
    res.setHeader("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'");
    const path = (req.url ?? "/").split("?")[0] ?? "/";
    if (path === "/health") {
      pool.query("SELECT 1").then(() => 200, () => 500).then((code) => {
        res.writeHead(code, { "Content-Type": "application/json", "Cache-Control": "no-store" }).end(JSON.stringify({ status: code === 200 ? "ok" : "no database" }));
      });
      return;
    }
    if (path === "/graphql") {
      if (req.method === "POST" && !(Number(req.headers["content-length"]) <= MAX_BODY)) {
        res.writeHead(413, { "Content-Type": "application/json" }).end(JSON.stringify({ errors: [{ message: "That is too long." }] }));
        return;
      }
      res.setHeader("Cache-Control", "no-store");
      void graphql(req, res);
      return;
    }
    const file = join(web, normalize(path === "/" ? "/index.html" : path));
    if (!file.startsWith(normalize(web)) || !types[extname(file)] || !existsSync(file)) {
      res.writeHead(404, { "Content-Type": "text/plain" }).end("Not found");
      return;
    }
    res.writeHead(200, { "Content-Type": types[extname(file)], "Cache-Control": path.startsWith("/assets/") ? "public, max-age=31536000, immutable" : "no-cache" });
    createReadStream(file).pipe(res);
  }).listen(Number(process.env.PORT ?? 8080), () => console.log("ready"));
}

start().catch((e) => { console.error(e); process.exit(1); });
