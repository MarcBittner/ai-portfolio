import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".wasm": "application/wasm", ".svg": "image/svg+xml", ".data": "application/octet-stream", ".gz": "application/gzip",
};

/** The browser itself refuses to send anything to another host. WebAssembly needs its own word to start. */
export const POLICY = [
  "default-src 'none'", "script-src 'self' 'wasm-unsafe-eval'", "worker-src 'self'", "connect-src 'self'", "style-src 'self'",
  "img-src 'self' data:", "base-uri 'none'", "form-action 'none'", "frame-ancestors 'self'",
].join("; ");

export function createServer(root: string): http.Server {
  // Only files that exist at start are served, so no path from a request ever reaches the disk.
  const files = new Map(fs.readdirSync(root, { recursive: true, withFileTypes: true }).filter((entry) => entry.isFile())
    .map((entry) => path.join(entry.parentPath, entry.name)).map((full) => [`/${path.relative(root, full).split(path.sep).join("/")}`, full]));

  return http.createServer((request, response) => {
    const send = (status: number, type: string, body: string): void => { response.writeHead(status, { "content-type": type }).end(request.method === "HEAD" ? undefined : body); };
    response.setHeader("content-security-policy", POLICY);
    response.setHeader("x-content-type-options", "nosniff");
    response.setHeader("referrer-policy", "no-referrer");
    request.resume();
    if (request.method !== "GET" && request.method !== "HEAD") {
      response.setHeader("allow", "GET, HEAD");
      return send(405, "text/plain", "This server only hands out its own files. It accepts no upload.\n");
    }
    const name = (request.url ?? "/").split("?")[0]!;
    if (name === "/health") return send(200, "application/json", '{"status":"ok"}');
    const wanted = name === "/" ? "/index.html" : name;
    const file = files.get(wanted);
    if (!file) return send(404, "text/plain", "Not found\n");
    const zipped = /\bgzip\b/.test(String(request.headers["accept-encoding"])) && files.get(`${wanted}.zipped`);
    response.writeHead(200, {
      "content-type": TYPES[path.extname(wanted)] ?? "application/octet-stream", vary: "accept-encoding",
      "cache-control": wanted.startsWith("/assets/") ? "public, max-age=31536000, immutable" : "no-cache, no-transform",
      ...(zipped && { "content-encoding": "gzip" }),
    });
    if (request.method === "HEAD") return void response.end();
    fs.createReadStream(zipped || file).on("error", () => response.destroy()).pipe(response);
  });
}

if (import.meta.main) {
  process.on("SIGTERM", () => process.exit(0)); // as the first process of a container, Node would ignore it
  const port = Number(process.env.PORT ?? 8080);
  createServer(path.join(import.meta.dirname, "dist")).listen(port, () => console.log(`Listening on ${port}`));
}
