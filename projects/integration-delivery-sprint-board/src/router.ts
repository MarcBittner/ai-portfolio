import { Board } from "./board";
import { checkInitiative, sampleInitiative, type Initiative } from "./initiative";
import { reviewChange, SAMPLE_CHANGE } from "./review";

export interface Res { status: number; body: unknown; }

export class Api {
  board = new Board();

  handle(method: string, path: string, body: any): Res {
    const ok = (b: unknown, status = 200): Res => ({ status, body: b });
    if (method === "GET" && path === "/health") return ok({ ok: true });
    if (method === "GET" && path === "/api/initiative") return ok(sampleInitiative());
    if (method === "POST" && path === "/api/initiative/check") {
      if (!body || !Array.isArray(body.teams) || !Array.isArray(body.deps)) return ok({ error: "teams and deps arrays are required" }, 422);
      return ok(checkInitiative(body as Initiative));
    }
    if (method === "GET" && path === "/api/review/sample") return ok({ code: SAMPLE_CHANGE });
    if (method === "POST" && path === "/api/review") {
      if (!body || typeof body.code !== "string" || body.code.length > 6000) return ok({ error: "code (string, up to 6000 characters) is required" }, 422);
      return ok(reviewChange(body.code));
    }
    if (method === "GET" && path === "/api/board") return ok({ cards: this.board.cards, ...this.board.summary() });
    if (method === "POST" && path === "/api/board/reset") { this.board.reset(); return ok({ cards: this.board.cards, ...this.board.summary() }); }
    const m = /^\/api\/board\/([\w-]+)\/(move|fact)$/.exec(path);
    if (method === "POST" && m) {
      if (m[2] === "move") {
        const r = this.board.move(m[1], String(body?.to));
        if (!r.card) return ok({ error: r.reasons[0] }, r.reasons[0] === "Unknown card." ? 404 : 422);
        return ok({ ...r, ...this.board.summary() }, r.ok ? 200 : 409);
      }
      const card = this.board.set(m[1], String(body?.fact), body?.value === true);
      return card ? ok({ card }) : ok({ error: "unknown card or fact" }, 404);
    }
    return ok({ error: "not found" }, 404);
  }
}
