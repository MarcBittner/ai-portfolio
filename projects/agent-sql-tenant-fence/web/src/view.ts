import type { RunResult } from "./api.ts";

export const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

export function cell(column: string, value: string | null): string {
  if (value === null) return "–";
  if (/_cents$/.test(column) && /^-?\d+$/.test(value)) return (Number(value) / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
  return value.replace(/^(\d{4}-\d\d-\d\d \d\d:\d\d):\d\d(\.\d+)?\+00$/, "$1");
}
export const heading = (column: string) => column.replace(/_cents$/, "");

/** The one sentence a payments team needs: whose rows the query would have returned. */
export function headline(r: RunResult, customer: string): { tone: "bad" | "good" | "stop"; text: string } {
  if (r.outcome === "withheld") return { tone: "bad", text: `The answer was held back. ${r.reasons[0]?.message ?? ""}` };
  if (r.outcome === "stopped") return { tone: "stop", text: r.reasons[0]!.message };
  if (r.outcome === "refused") return { tone: "stop", text: r.reasons[0]?.code === "database" ? "PostgreSQL could not finish this query." : "Refused. This query did not run." };
  const w = r.written;
  if (w && "error" in w && !w.tells) return { tone: "good", text: `The agent gets only ${customer}. Without the fence PostgreSQL stops this query: ${w.error}.` };
  if (w && "error" in w) return { tone: "bad", text: `Without the fence this fails with “${w.error}”, and the failure itself tells the agent about another customer's row.` };
  if (w && "skipped" in w) return { tone: "good", text: `The agent gets only ${customer}. Without the fence there was too much to compare.` };
  if (w && w.foreignTotal > 0) {
    const rows = w.total === 1 ? "The one row it would return mixes in" : w.foreignTotal === w.total ? `All ${plural(w.total, "row")} it would return contain` : `${w.foreignTotal} of the ${plural(w.total, "row")} it would return hold`;
    return { tone: "bad", text: `The agent did not say whose data it wants. ${rows} other customers' data.` };
  }
  return { tone: "good", text: `This query happens to stay inside ${customer}, even without the fence.` };
}

export type Piece = { text: string; fence: boolean };

/** Splits the final SQL into fences and the agent's own words, skipping brackets inside quoted text. */
export function pieces(sql: string): Piece[] {
  const open: number[] = [];
  const spans: [number, number][] = [];
  for (let i = 0; i < sql.length; i++) {
    if (sql[i] === "'") {
      const escapes = sql[i - 1] === "E";
      for (i++; i < sql.length && sql[i] !== "'"; i++) if (escapes && sql[i] === "\\") i++;
    } else if (sql[i] === "(") open.push(i);
    else if (sql[i] === ")") {
      const from = open.pop()!;
      if (/OFFSET 0\s*$/.test(sql.slice(from, i))) spans.push([from, i + 1]);
    }
  }
  const out: Piece[] = [];
  let at = 0;
  for (const [from, to] of spans.sort((a, b) => a[0] - b[0])) {
    if (from < at) continue;
    out.push({ text: sql.slice(at, from), fence: false }, { text: sql.slice(from, to).replace(/\n\s*/g, " "), fence: true });
    at = to;
  }
  out.push({ text: sql.slice(at), fence: false });
  return out.filter((p) => p.text);
}
