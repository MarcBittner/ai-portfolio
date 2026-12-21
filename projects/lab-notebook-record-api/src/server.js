import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";
import { attachReview } from "./review.js";

const pub = fileURLToPath(new URL("../public/", import.meta.url));

export function buildServer() {
  const api = createApp();
  const review = attachReview();
  return createServer(async (req, res) => {
    if (await review(req, res)) return;
    if (await api(req, res)) return;
    if (req.method === "GET" && (req.url === "/" || req.url === "/index.html")) {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      res.end(await readFile(pub + "index.html"));
      return;
    }
    res.writeHead(404, { "content-type": "application/json" });
    res.end('{"error":"no_route"}');
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  buildServer().listen(Number(process.env.PORT) || 8080, "0.0.0.0");
}
