import { randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { pathToFileURL } from "node:url";
import { info, THRESHOLDS } from "./info.js";
import { Refused, Runner } from "./runner.js";

const FILES: Record<string, [string, string]> = {
  "/": ["index.html", "text/html; charset=utf-8"],
  "/app.js": ["app.js", "text/javascript; charset=utf-8"],
  "/style.css": ["style.css", "text/css; charset=utf-8"],
};

const json = (res: ServerResponse, status: number, body: unknown) =>
  res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" }).end(JSON.stringify(body));

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 1000) throw new Refused(422, "That is too long.");
  }
  try {
    const value = JSON.parse(text || "{}");
    if (value && typeof value === "object") return value;
  } catch {
    // Refused below.
  }
  throw new Refused(422, "That is not a request this page sends.");
}

export function app(runner: Runner) {
  return createServer(async (req, res) => {
    try {
      const path = (req.url ?? "/").split("?")[0];
      if (req.method === "GET" && path === "/health") return json(res, 200, { ok: true });
      if (req.method === "GET" && Object.hasOwn(FILES, path)) {
        const [file, type] = FILES[path];
        return res.writeHead(200, { "content-type": type }).end(readFileSync(new URL(`../dist/web/${file}`, import.meta.url)));
      }
      let visitor = /(?:^|; )v=([0-9a-f]{32})\b/.exec(req.headers.cookie ?? "")?.[1];
      if (!visitor) {
        visitor = randomBytes(16).toString("hex");
        res.setHeader("set-cookie", `v=${visitor}; Path=/; HttpOnly; SameSite=Lax`);
      }
      if (req.method === "GET" && path === "/api/start") return json(res, 200, { ...info(), run: await runner.latest(visitor) });
      if (req.method === "POST" && path === "/api/reset") {
        await runner.reset(visitor);
        return json(res, 200, { ok: true });
      }
      if (req.method === "POST" && path === "/api/runs") {
        const { threshold } = await body(req);
        if (!THRESHOLDS.includes(threshold as number)) throw new Refused(422, "Pick one of the scores in the list.");
        return json(res, 200, { id: await runner.start(visitor, threshold as number) });
      }
      const [, id, action] = /^\/api\/runs\/([0-9a-f-]{36})(?:\/(stop|go|review))?$/.exec(path) ?? [];
      if (!id || !(await runner.view(id, visitor))) return json(res, 404, { error: "Not found. Press Reset sample data." });
      if (req.method === "GET" && !action) return json(res, 200, await runner.view(id, visitor));
      if (req.method !== "POST" || !action) return json(res, 404, { error: "Not found." });
      if (action === "stop") await runner.stop(id);
      if (action === "go") await runner.go(id);
      if (action === "review") {
        const { claim, value } = await body(req);
        if (typeof claim !== "string" || !Number.isInteger(value) || (value as number) < 0 || (value as number) > 10_000_000) {
          throw new Refused(422, "Type a whole number of dollars from 0 to 10,000,000.");
        }
        await runner.review(id, claim, value as number);
      }
      return json(res, 200, await runner.view(id, visitor));
    } catch (error) {
      if (error instanceof Refused) return json(res, error.status, { error: error.message });
      console.error(error);
      return json(res, 500, { error: "Something went wrong here. Press Reset sample data." });
    }
  });
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const runner = new Runner();
  await runner.setup();
  const server = app(runner).listen(Number(process.env.PORT ?? 8080));
  process.on("SIGTERM", async () => {
    server.close();
    await runner.close();
    process.exit(0);
  });
}
