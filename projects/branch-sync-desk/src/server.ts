import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const root = new URL("../../", import.meta.url);
const files: Record<string, [string, string]> = {
  "/": ["public/index.html", "text/html"],
  "/style.css": ["public/style.css", "text/css"],
  "/app.js": ["dist/src/app.js", "text/javascript"],
  "/merge.js": ["dist/src/merge.js", "text/javascript"],
  "/plan.js": ["dist/src/plan.js", "text/javascript"],
  "/repo.js": ["dist/src/repo.js", "text/javascript"],
};

createServer(async (req, res) => {
  const path = (req.url ?? "/").split("?")[0];
  if (path === "/health") return void res.writeHead(200).end("ok");
  if (!Object.hasOwn(files, path)) return void res.writeHead(404).end("not found");
  const [file, type] = files[path];
  res.writeHead(200, {
    "content-type": `${type}; charset=utf-8`,
    "cache-control": "private, no-store",
    "content-security-policy": "default-src 'self'; img-src data:; script-src 'self' https://static.cloudflareinsights.com",
    "x-content-type-options": "nosniff",
  });
  res.end(await readFile(new URL(file, root)));
}).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
