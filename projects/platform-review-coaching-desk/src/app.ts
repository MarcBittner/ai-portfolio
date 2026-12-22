import { CHANGES, ENGINEERS } from "./data.js";
import { SIGNALS, roadmap } from "./health.js";
import { checkNote, checkWaiver, review, themes, type Waiver } from "./review.js";
import { RULES } from "./standard.js";

const isWaiver = (w: any): w is Waiver =>
  !!w && [w.ruleId, w.changeId, w.reason, w.owner].every((x) => typeof x === "string") && typeof w.days === "number";

export function handle(method: string, path: string, raw: string): { status: number; body: unknown } {
  const bad = (status: number, error: string) => ({ status, body: { error } });
  if (path === "/health") return { status: 200, body: { ok: true } };
  if (method === "GET" && path === "/api/overview")
    return { status: 200, body: {
      signals: SIGNALS, roadmap: roadmap(),
      standard: RULES.map(({ id, kind, title, severity, waivable, fix }) => ({ id, kind, title, severity, waivable, fix })),
      team: Object.entries(ENGINEERS).map(([name, p]) => ({ name, ...p, themes: themes(name) })),
      changes: CHANGES.map((c) => ({ id: c.id, author: c.author, title: c.title, verdict: review(c).verdict })),
    } };
  if (method !== "POST") return bad(404, "not found");

  let body: any;
  try { body = JSON.parse(raw || "{}"); } catch { return bad(400, "body is not JSON"); }
  const waivers: Waiver[] = Array.isArray(body?.waivers) ? body.waivers.filter(isWaiver) : [];

  if (path === "/api/waiver") {
    if (!isWaiver(body?.waiver)) return bad(400, "waiver needs ruleId, changeId, reason, owner, days");
    const error = checkWaiver(body.waiver);
    return error ? bad(409, error) : { status: 200, body: { accepted: body.waiver } };
  }

  let change = CHANGES.find((c) => c.id === body?.changeId);
  if (!change && typeof body?.code === "string" && typeof body?.path === "string" && body.code.trim())
    change = { id: "PASTED", author: "Author", title: "Pasted change", path: body.path, code: body.code };
  if (!change) return bad(400, "send changeId, or path and code");
  const result = review(change, waivers);

  if (path === "/api/review") return { status: 200, body: result };
  if (path === "/api/send") {
    const problems = checkNote(typeof body.note === "string" ? body.note : "", result.findings);
    return problems.length ? { status: 409, body: { problems } } : { status: 200, body: { sent: true, to: change.author } };
  }
  return bad(404, "not found");
}
