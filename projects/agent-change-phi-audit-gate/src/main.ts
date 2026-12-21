import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { EvidenceLog } from "./evidence";
import { review } from "./rules";
import { SAMPLES, SAMPLE_ORDER } from "./samples";
import { BadChange, Change, Verdict } from "./types";

const INDEX = readFileSync(join(__dirname, "static", "index.html"), "utf8");
const log = new EvidenceLog();

const send = (res: ServerResponse, code: number, body: unknown, type = "application/json") => {
  const payload = Buffer.from(type === "application/json" ? JSON.stringify(body) : String(body));
  res.writeHead(code, { "content-type": type, "cache-control": "no-store", "content-length": payload.length });
  res.end(payload);
};

function readBody(req: IncomingMessage): Promise<unknown> {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks: Buffer[] = [];
    req.on("data", (c: Buffer) => {
      size += c.length;
      if (size > 200_000) {
        reject(new BadChange("request too large"));
        req.destroy();
      } else chunks.push(c);
    });
    req.on("end", () => {
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString("utf8") || "null"));
      } catch {
        reject(new BadChange("body is not valid JSON"));
      }
    });
  });
}

export async function route(method: string, path: string, body: () => Promise<unknown>): Promise<[number, unknown, string?]> {
  if (method === "GET" && path === "/") return [200, INDEX, "text/html; charset=utf-8"];
  if (method === "GET" && path === "/health") return [200, { ok: true }];
  if (method === "GET" && path === "/api/samples") return [200, SAMPLE_ORDER.map((id) => ({ id, ...SAMPLES[id] }))];
  if (method === "POST" && path === "/api/review") {
    const c = (await body()) as Change;
    const v = review(c);
    return [200, { ...v, evidence: log.append(c.title ?? "untitled change", v, v.verdict === "pass" ? (v.humanReview ? "waiting for a human" : "merge") : "returned to the agent") }];
  }
  if (method === "POST" && path === "/api/approve") {
    const b = (await body()) as { seq?: number; reviewer?: string } | null;
    const e = log.entries.find((x) => x.seq === b?.seq);
    if (!e || !b?.reviewer?.trim()) throw new BadChange("an evidence entry and a reviewer name are required");
    if (e.verdict !== "pass") return [409, { error: "a blocked or held change cannot be approved; it goes back to the agent" }];
    const v: Verdict = { verdict: "pass", humanReview: false, findings: [], stages: [] };
    return [200, log.append(`approval of #${e.seq} by ${b.reviewer.trim().slice(0, 40)}`, v, "merged after human review")];
  }
  if (method === "GET" && path === "/api/evidence") return [200, { entries: log.entries, chain: log.verify() }];
  return [404, { error: "not found" }];
}

if (require.main === module) {
  createServer(async (req, res) => {
    try {
      const [code, body, type] = await route(req.method ?? "GET", (req.url ?? "/").split("?")[0], () => readBody(req));
      send(res, code, body, type);
    } catch (e) {
      send(res, e instanceof BadChange ? 422 : 500, { error: e instanceof BadChange ? e.message : "internal error" });
    }
  }).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
}
