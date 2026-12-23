import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { Book } from "./book.js";
import { understand, asFilters } from "./ask.js";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const FILES: Record<string, [string, string]> = {
  "/": ["web/index.html", "text/html; charset=utf-8"],
  "/style.css": ["web/style.css", "text/css"],
  "/app.js": ["dist/web/app.js", "text/javascript"],
};

const send = (res: ServerResponse, status: number, body: unknown) => {
  res.writeHead(status, { "Content-Type": "application/json" });
  res.end(JSON.stringify(body));
};

async function input(req: IncomingMessage): Promise<Record<string, unknown>> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 4000) throw new Error("too large");
  }
  const body: unknown = JSON.parse(text || "{}");
  if (!body || typeof body !== "object") throw new Error("not an object");
  return body as Record<string, unknown>;
}

export function server(book: Book) {
  return createServer(async (req, res) => {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    try {
      if (req.method === "GET") {
        if (path === "/health") return send(res, 200, { ok: true });
        if (path === "/api/state") return send(res, 200, await book.state());
        if (path === "/api/live") {
          res.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-cache", "X-Accel-Buffering": "no" });
          res.write("data: hello\n\n");
          const stop = book.subscribe(() => res.write("data: changed\n\n"));
          const beat = setInterval(() => res.write(": beat\n\n"), 25000);
          req.on("close", () => { clearInterval(beat); stop(); });
          return;
        }
        const file = FILES[path];
        if (file) {
          res.writeHead(200, { "Content-Type": file[1] });
          return res.end(await readFile(ROOT + file[0]));
        }
      }
      if (req.method === "POST") {
        const body = await input(req);
        if (path === "/api/ask") {
          const text = String(body.text ?? "").trim().slice(0, 300);
          if (!text) return send(res, 400, { message: "Say what you are looking for." });
          const { filters, by } = await understand(text);
          return send(res, 200, { filters, by, tables: await book.search(filters) });
        }
        if (path === "/api/search") return send(res, 200, { tables: await book.search(asFilters(body)) });
        if (path === "/api/reserve") {
          const guest = String(body.guest ?? "").trim().slice(0, 40);
          const key = String(body.requestKey ?? "").slice(0, 80);
          if (!guest || !key) return send(res, 400, { message: "A guest name is needed." });
          const out = await book.reserve(Number(body.slotId) | 0, guest, Number(body.party), key);
          return send(res, out.status, out);
        }
        if (path === "/api/cancel") return send(res, (await book.cancel(Number(body.id) | 0)) ? 200 : 404, {});
        if (path === "/api/venue") return send(res, (await book.setHidden(String(body.key), body.hidden === true)) ? 200 : 404, {});
        if (path === "/api/reset") {
          await book.reset();
          return send(res, 200, {});
        }
      }
      send(res, 404, { message: "Not found" });
    } catch (e) {
      if (e instanceof SyntaxError || (e as Error).message.startsWith("not an") || (e as Error).message === "too large") return send(res, 400, { message: "Bad request" });
      console.error(e);
      send(res, 500, { message: "Something went wrong" });
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT ?? 8080);
  server(await Book.open()).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
}
