import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const FILES = { "/": "index.html", "/app.mjs": "app.mjs", "/cut.mjs": "cut.mjs", "/app.css": "app.css" };
const TYPES = { html: "text/html", mjs: "text/javascript", css: "text/css" };
const HEADERS = {
  "Content-Security-Policy": "default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; frame-ancestors 'none'",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "Cache-Control": "no-cache",
};

export const server = createServer(async (req, res) => {
  const path = req.url.split("?")[0];
  const file = Object.hasOwn(FILES, path) ? FILES[path] : null;
  if (path === "/health") return res.writeHead(200, HEADERS).end("ok");
  if (!file || (req.method !== "GET" && req.method !== "HEAD")) return res.writeHead(404, HEADERS).end("not found");
  const body = await readFile(new URL(`./web/${file}`, import.meta.url));
  res.writeHead(200, { ...HEADERS, "Content-Type": `${TYPES[file.split(".").pop()]}; charset=utf-8` }).end(body);
});

if (process.argv[1] === new URL(import.meta.url).pathname) server.listen(Number(process.env.PORT || 8080), "0.0.0.0");
