import { RULES } from "./rulebook";
import type { Report } from "./gate";
import { undoRepair, type Repair } from "./undo";

export interface Ask {
  code: string;
  intent: string;
  problems: string[];
}
export type Reply = { source: "model"; label: string; code: string } | { source: "rules"; reason: string };

export type Suggestion = { by: string; fromModel: boolean; note: string; repair: Repair | null };

export function problemsOf(report: Report): string[] {
  const seen = new Map<string, number>();
  const listed = report.newBreaks.filter((b) => {
    const n = seen.get(b.rule) ?? 0;
    seen.set(b.rule, n + 1);
    return n < 3;
  });
  // Ids stay in the browser: a pasted census may use real ones.
  const lines = listed.map((b) => `${RULES[b.rule].name}: ${b.message}`);
  const tests = [...report.own, ...report.kept].filter((t) => !t.pass).map((t) => (report.own.includes(t) ? `Test fails: ${t.name}. ${t.detail}` : `Kept test fails. ${t.detail}`));
  const all = [...lines, ...tests];
  return (all.length ? all : [report.headline]).slice(0, 8).map((s) => s.slice(0, 400));
}

/** Just past the server's own limit, so a connection that goes quiet still ends in an answer. */
const MODEL_WAIT_MS = 100_000;

export async function askServer(ask: Ask): Promise<Reply> {
  try {
    const r = await fetch("/api/repair", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(ask), signal: AbortSignal.timeout(MODEL_WAIT_MS) });
    if (!r.ok) return { source: "rules", reason: "The model could not be asked." };
    return (await r.json()) as Reply;
  } catch {
    return { source: "rules", reason: "The server did not answer." };
  }
}

export async function suggest(base: string, ask: Ask, replay: (code: string) => Promise<Report>, server = askServer): Promise<Suggestion> {
  const reply = await server(ask);
  let why: string;
  if (reply.source === "model") {
    const report = await replay(reply.code);
    if (report.verdict === "ship")
      return { by: reply.label, fromModel: true, note: "Its code was replayed before you saw it.", repair: { code: reply.code, report, undone: [] } };
    why = `The model's code was replayed and refused: ${report.headline}`;
  } else why = reply.reason;

  const repair = await undoRepair(base, ask.code, replay);
  return { by: "Rule-based, no model", fromModel: false, note: why, repair };
}
