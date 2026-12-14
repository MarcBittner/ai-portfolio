import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { extname, join, normalize } from "node:path";

const WEB = join(__dirname, "..", "web");
const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".css": "text/css",
  ".svg": "image/svg+xml",
};
const NAMES = ["Trail shell", "Canvas tote", "Merino crew", "Field boots", "Rain cap", "Linen shirt", "Wool socks", "Day pack"];

let productRequests = 0;

function products() {
  return NAMES.flatMap((n, i) =>
    [0, 1, 2, 3, 4].map((v) => ({
      sku: `SKU-${String(i * 5 + v + 100)}`,
      name: `${n} ${["S", "M", "L", "XL", "XXL"][v]}`,
      price: Math.round((18 + i * 7.5 + v * 2) * 100) / 100,
      stock: (i * 13 + v * 7) % 40,
    })),
  );
}

createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://x");
  if (url.pathname === "/health") {
    res.writeHead(200, { "content-type": "text/plain" }).end("ok");
    return;
  }
  if (url.pathname === "/api/products") {
    productRequests += 1;
    await new Promise((r) => setTimeout(r, 350));
    const body = JSON.stringify({ rows: products(), serverRequests: productRequests });
    const etag = `"${createHash("sha1").update(JSON.stringify(products())).digest("hex").slice(0, 12)}"`;
    res.writeHead(200, { "content-type": "application/json", etag, "cache-control": "no-cache" }).end(body);
    return;
  }
  const rel = normalize(url.pathname === "/" ? "/index.html" : url.pathname).replace(/^(\.\.[/\\])+/, "");
  try {
    const data = await readFile(join(WEB, rel));
    res.writeHead(200, { "content-type": TYPES[extname(rel)] ?? "application/octet-stream" }).end(data);
  } catch {
    const data = await readFile(join(WEB, "index.html"));
    res.writeHead(200, { "content-type": TYPES[".html"] }).end(data);
  }
}).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
