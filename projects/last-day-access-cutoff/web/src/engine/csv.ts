import type { Handover, Kind, Tool, Way } from "./types";

export interface Parsed<T> { rows: T[]; errors: string[] }

const COLUMNS = ["way", "kind", "records", "sign_in", "removal", "removal_minutes", "session_minutes", "hands_on_minutes",
  "closes_with", "online_in_minutes", "handover", "handover_by", "handover_minutes", "if_missed", "tool", "step", "later",
  "on_checklist"] as const;
const REQUIRED = ["way", "kind", "records", "hands_on_minutes"];
const KINDS: Kind[] = ["identity", "app", "token", "shared", "forward", "device"];
const TOOLS: Tool[] = ["entra", "exchange", "intune", "google", "manual"];
export const MAX_ROWS = 40;
const MAX_IT_HANDOVERS = 6;

export function parseCsv(text: string): { line: number; cells: string[] }[] {
  const rows: { line: number; cells: string[] }[] = [];
  let cells: string[] = [], value = "", quoted = false, line = 1, start = 1;
  const end = () => {
    cells.push(value.trim());
    if (cells.some((c) => c)) rows.push({ line: start, cells });
    cells = []; value = "";
  };
  const s = text.replace(/^\ufeff/, "").replace(/\r\n?/g, "\n");
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c !== '"') value += c;
      else if (s[i + 1] === '"') { value += '"'; i++; }
      else quoted = false;
    } else if (c === '"' && !value.trim()) { quoted = true; value = ""; }
    else if (c === ",") { cells.push(value.trim()); value = ""; }
    else if (c === "\n") { end(); start = line; }
    else value += c;
  }
  end();
  return rows;
}

/** A leading = + - or @ would run as a formula when the file is opened in a spreadsheet. */
export function cell(v: string | number): string {
  let s = String(v);
  if (typeof v === "string" && /^[=+\-@\t]/.test(s)) s = `'${s}`;
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

/** Rows as records keyed by header name, or one error when the header is not ours. */
export function readTable(text: string, required: string[]): Parsed<{ line: number; get: (k: string) => string }> {
  const [head, ...body] = parseCsv(text);
  const names = head?.cells.map((c) => c.toLowerCase().replace(/\s+/g, "_")) ?? [];
  const missing = required.filter((r) => !names.includes(r));
  if (missing.length) return { rows: [], errors: [`The first line must name the columns. Missing: ${missing.join(", ")}.`] };
  return {
    rows: body.map((r) => ({ line: r.line, get: (k) => (r.cells[names.indexOf(k)] ?? "").replace(/^'(?=[=+\-@\t])/, "") })),
    errors: [],
  };
}

/** Rules that hold for one row and for the list as a whole. Used for pasted lists and for edits on the screen. */
export function problems(ways: Way[]): { wayId: string; text: string }[] {
  const out: { wayId: string; text: string }[] = [];
  const identity = ways.find((w) => w.kind === "identity");
  const seen = new Set<string>();
  for (const w of ways) {
    const say = (text: string) => out.push({ wayId: w.id, text });
    const parent = ways.find((p) => p.id === w.closesWith);
    if (seen.has(w.name.toLowerCase())) { say(`"${w.name}" is on the list twice`); continue; }
    seen.add(w.name.toLowerCase());
    if (w.kind === "identity") {
      if (w !== identity) say("only one identity row is possible");
      if (w.handsOn === null) say("the identity row needs hands_on_minutes");
      if (w.records > 0) say("put member records on the apps, not on the identity row");
      continue;
    }
    if (w.kind === "app" && !w.signIn) { say("an app needs sign_in: sso or password"); continue; }
    if (!identity && (w.signIn === "sso" || w.removal === "removes")) { say("this row depends on single sign-on, but the list has no identity row"); continue; }
    const endsItself = w.kind === "app" && (w.removal === "removes" || (w.signIn === "sso" && w.sessionMinutes !== null));
    if (w.handsOn === null && !endsItself) say("nothing on this row closes it: give hands_on_minutes");
    if (w.closesWith && (parent?.kind !== "app" || w.kind === "app")) say("closes_with must name an app on this list, and only a key, rule or shared login can have it");
  }
  if (ways.filter((w) => w.handover?.by === "it").length > MAX_IT_HANDOVERS) {
    out.push({ wayId: ways[0].id, text: `at most ${MAX_IT_HANDOVERS} handovers by IT can be planned` });
  }
  return out;
}

export function readWays(text: string): Parsed<Way> {
  const table = readTable(text, REQUIRED);
  if (table.errors.length) return { rows: [], errors: table.errors };
  if (!table.rows.length) return { rows: [], errors: ["The list has a header but no rows."] };
  if (table.rows.length > MAX_ROWS) return { rows: [], errors: [`The list has ${table.rows.length} rows. The limit is ${MAX_ROWS}.`] };

  const errors: { line: number; text: string }[] = [];
  const lineOf = new Map<string, number>();
  const rows: Way[] = [];
  for (const { line, get } of table.rows) {
    const bad: string[] = [];
    const num = (k: string, min: number, max: number): number | null => {
      const v = get(k);
      if (!v) return null;
      if (!/^\d+$/.test(v) || +v < min || +v > max) { bad.push(`${k} must be a whole number from ${min} to ${max}, not "${v}"`); return null; }
      return +v;
    };
    const pick = <T extends string>(k: string, allowed: readonly T[], fallback: T | null): T | null => {
      const v = get(k).toLowerCase();
      if (!v) return fallback;
      if (allowed.includes(v as T)) return v as T;
      bad.push(`${k} must be ${allowed.join(", ")}, not "${v}"`);
      return fallback;
    };
    const name = get("way");
    const kind = pick("kind", KINDS, null);
    if (!name) bad.push("the way needs a name");
    if (!kind && !get("kind")) bad.push(`kind must be ${KINDS.join(", ")}`);
    if (!get("records")) bad.push("records is empty: write 0 if no member records can be reached");
    let handover: Handover | null = null;
    if (get("handover")) {
      const by = pick("handover_by", ["leaver", "it"] as const, null);
      const minutes = num("handover_minutes", 1, 600);
      if (by && minutes) handover = { what: get("handover"), by, minutes, ifMissed: get("if_missed") || `Not handed over: ${get("handover")}.` };
      else if (!bad.length) bad.push("a handover needs handover_by (leaver or it) and handover_minutes");
    }
    const removal = pick("removal", ["none", "creates", "removes"] as const, "none")!;
    const removalMinutes = num("removal_minutes", 0, 100000);
    if (removal === "removes" && removalMinutes === null && !bad.length) bad.push("removal is removes, so removal_minutes is needed");
    const w: Way = {
      id: `w${line}`, name, kind: kind ?? "app", records: num("records", 0, 10_000_000) ?? 0,
      signIn: pick("sign_in", ["sso", "password"] as const, null), removal, removalMinutes: removalMinutes ?? 0,
      sessionMinutes: num("session_minutes", 0, 1_000_000), handsOn: num("hands_on_minutes", 1, 600), closesWith: get("closes_with") || null,
      onlineIn: num("online_in_minutes", 0, 1_000_000), handover, tool: pick("tool", TOOLS, "manual")!,
      step: get("step") || (get("hands_on_minutes") ? `Close ${name}` : ""), later: get("later"),
      onChecklist: /^(yes|y|true|x|1)$/i.test(get("on_checklist")),
    };
    if (bad.length) errors.push({ line, text: bad[0] });
    lineOf.set(w.id, line);
    rows.push(w);
  }
  for (const w of rows) {
    if (!w.closesWith) continue;
    const parent = rows.find((p) => p.name.toLowerCase() === w.closesWith!.toLowerCase());
    if (parent) w.closesWith = parent.id;
    else errors.push({ line: lineOf.get(w.id)!, text: `closes_with names "${w.closesWith}", which is not on the list` });
  }
  const reported = new Set(errors.map((e) => e.line));
  for (const p of problems(rows)) {
    const line = lineOf.get(p.wayId)!;
    if (!reported.has(line)) errors.push({ line, text: p.text });
  }
  errors.sort((a, b) => a.line - b.line);
  return errors.length ? { rows: [], errors: errors.map((e) => `Line ${e.line}: ${e.text}.`) } : { rows, errors: [] };
}

export function writeWays(ways: Way[]): string {
  const opt = (v: number | null) => v ?? "";
  const lines = ways.map((w) => [w.name, w.kind, w.uncounted ? "" : w.records, w.signIn ?? "", w.removal, w.removal === "removes" ? w.removalMinutes : "",
    opt(w.sessionMinutes), opt(w.handsOn), ways.find((p) => p.id === w.closesWith)?.name ?? "", opt(w.onlineIn),
    w.handover?.what ?? "", w.handover?.by ?? "", w.handover?.minutes ?? "", w.handover?.ifMissed ?? "", w.tool, w.step, w.later,
    w.onChecklist ? "yes" : "no"].map(cell).join(","));
  return [COLUMNS.join(","), ...lines].join("\n") + "\n";
}
