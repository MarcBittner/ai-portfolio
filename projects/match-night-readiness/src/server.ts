import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { App } from "./app.js";

const app = new App();
const root = new URL("../../public/", import.meta.url);
const FILES: Record<string, [string, string]> = {
  "/": ["index.html", "text/html; charset=utf-8"],
  "/style.css": ["style.css", "text/css"],
  "/main.js": ["main.js", "text/javascript"],
};

createServer(async (req, res) => {
  const path = new URL(req.url ?? "/", "http://local").pathname;
  const send = (status: number, type: string, body: string | Buffer) => {
    res.writeHead(status, { "content-type": type, "cache-control": "no-store", "x-content-type-options": "nosniff" });
    res.end(body);
  };
  const json = (status: number, body: unknown) => send(status, "application/json", JSON.stringify(body));
  try {
    if (req.method === "GET" && path === "/health") return json(200, { ok: true });
    if (req.method === "GET" && path === "/api/state") return json(200, app.view());
    if (req.method === "GET" && path === "/api/k6") return send(200, "text/plain; charset=utf-8", app.k6());
    if (req.method === "POST" && path.startsWith("/api/")) {
      const [, , action = "", id] = path.split("/");
      const { status, error } = app.act(action, id);
      return json(status, { ...app.view(), error });
    }
    const file = FILES[path];
    if (req.method === "GET" && file) return send(200, file[1], await readFile(new URL(file[0], root)));
    return json(404, { error: "not found" });
  } catch (err) {
    console.error(err);
    return json(500, { error: "server error" });
  }
}).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
