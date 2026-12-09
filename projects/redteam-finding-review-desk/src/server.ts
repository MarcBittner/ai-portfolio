import { readFileSync } from "node:fs";
import { createServer, type ServerResponse } from "node:http";
import { FINDINGS } from "./findings.ts";
import { note } from "./note.ts";
import { gate, review, scorecard } from "./review.ts";
import type { Build } from "./target.ts";

const PAGE = readFileSync(new URL("../static/index.html", import.meta.url));
const BUILDS: Build[] = ["current", "quickfix", "fixed"];
let modelCalls: number[] = [];

function send(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
  res.end(JSON.stringify(body));
}

const server = createServer(async (req, res) => {
  try {
    const url = new URL(req.url ?? "/", "http://local");
    const [, a, b, c] = url.pathname.split("/");
    if (req.method === "GET" && url.pathname === "/") {
      res.writeHead(200, {
        "content-type": "text/html; charset=utf-8",
        "content-security-policy": "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:",
        "x-content-type-options": "nosniff",
      });
      return res.end(PAGE);
    }
    if (url.pathname === "/health") return send(res, 200, { status: "ok" });
    if (url.pathname === "/api/findings") {
      return send(res, 200, FINDINGS.map(({ id, title, route, claimed, claim }) => ({ id, title, route, claimed, claim })));
    }
    if (url.pathname === "/api/scorecard") return send(res, 200, await scorecard());
    if (a === "api" && b === "gate" && BUILDS.includes(c as Build)) return send(res, 200, await gate(c as Build));
    if (a === "api" && (b === "review" || b === "note")) {
      const f = FINDINGS.find((x) => x.id === c);
      if (!f) return send(res, 404, { error: "no such finding" });
      const r = await review(f);
      if (b === "review") return send(res, 200, r);
      if (req.method !== "POST") return send(res, 405, { error: "use POST" });
      const now = Date.now();
      modelCalls = modelCalls.filter((t) => now - t < 60_000);
      if (modelCalls.length >= 20) return send(res, 429, { error: "model limit reached, try again in a minute" });
      modelCalls.push(now);
      return send(res, 200, await note(r, String(req.headers["x-visitor-id"] ?? "").slice(0, 64)));
    }
    return send(res, 404, { error: "not found" });
  } catch (err) {
    console.error(err);
    return send(res, 500, { error: "internal error" });
  }
});

server.listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
