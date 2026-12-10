import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { LANES, TITLES, VERSIONS, VERSION_NOTES, buildBoard, type Version } from "./board";
import { SYSTEM, gatewayChat, prompt, type Chat } from "./model";
import { costPerBoard } from "./cost";
import { baselineFor, gate } from "./evals";
import { SAMPLES } from "./samples";

const MAX_BRIEF = 4000;

export function createApp(chat: Chat = gatewayChat, publicDir = join(__dirname, "..", "public")) {
  const stats = { boards: 0, liveBoards: 0, fallbacks: 0, notes: 0, modelNotes: 0, rejected: 0, blocked: 0, corrections: 0 };

  async function makeBoard(brief: string, live: boolean, version: Version, visitor: string) {
    const started = Date.now();
    const draft = buildBoard(brief, version);
    let reply, failure: string | undefined;
    if (live && draft.lines.length) {
      try {
        const answer = await chat(SYSTEM, prompt(draft.lines), visitor);
        if (answer.tier === "offline") failure = "Only the offline placeholder answered";
        else reply = answer;
      } catch (e) {
        failure = (e as Error).message;
      }
    }
    const board = reply ? buildBoard(brief, version, reply.text) : draft;
    const modelNotes = board.notes.filter((n) => n.by === "model").length;
    stats.boards++;
    stats.liveBoards += reply ? 1 : 0;
    stats.fallbacks += failure ? 1 : 0;
    stats.notes += board.notes.length;
    stats.modelNotes += modelNotes;
    stats.rejected += board.rejected.length;
    stats.blocked += board.blocked.length;
    return {
      ...board,
      source: reply ? { kind: "model", tier: reply.tier, label: reply.label, modelNotes } : { kind: "rules", version, failure },
      cost: costPerBoard(SYSTEM + prompt(draft.lines), draft.lines.length, reply),
      ms: Date.now() - started,
    };
  }

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(body));
  };
  const readJson = async (req: IncomingMessage): Promise<Record<string, unknown>> => {
    let data = "";
    for await (const chunk of req) {
      data += chunk;
      if (data.length > 4 * MAX_BRIEF) throw new Error("request too large");
    }
    return JSON.parse(data || "{}") ?? {};
  };
  const files: Record<string, [string, string]> = { "/": ["index.html", "text/html"], "/app.js": ["app.js", "text/javascript"] };
  const asVersion = (v: unknown, fallback: Version): Version => (VERSIONS.includes(v as Version) ? (v as Version) : fallback);

  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
    try {
      if (req.method === "GET" && url.pathname === "/health") return send(res, 200, { ok: true });
      if (req.method === "GET" && url.pathname === "/api/config") return send(res, 200, { lanes: LANES, titles: TITLES, versions: VERSION_NOTES, samples: SAMPLES });
      if (req.method === "GET" && url.pathname === "/api/stats") return send(res, 200, stats);
      if (req.method === "GET" && url.pathname === "/api/scorecard") {
        const v = asVersion(url.searchParams.get("candidate"), "v2");
        return send(res, 200, gate(v, baselineFor(v)));
      }
      if (req.method === "POST" && url.pathname === "/api/board") {
        const body = await readJson(req);
        const brief = typeof body.brief === "string" ? body.brief.trim() : "";
        if (!brief || brief.length > MAX_BRIEF) return send(res, 400, { error: `Paste a brief of 1 to ${MAX_BRIEF} characters.` });
        const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "anon").split(",")[0];
        return send(res, 200, await makeBoard(brief, body.live === true, asVersion(body.version, "v2"), visitor));
      }
      if (req.method === "POST" && url.pathname === "/api/correction") {
        stats.corrections++;
        return send(res, 200, stats);
      }
      const file = req.method === "GET" ? files[url.pathname] : undefined;
      if (file) {
        res.writeHead(200, { "content-type": file[1] });
        return res.end(readFileSync(join(publicDir, file[0])));
      }
      send(res, 404, { error: "not found" });
    } catch {
      send(res, 400, { error: "bad request" });
    }
  });
}
