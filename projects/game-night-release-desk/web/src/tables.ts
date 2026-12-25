export type App = { app: string; version: string; id: string; fridays: number[]; canForce: boolean };
export type Screen = { operation: string; screen: string; share: number; cost: number };
export type Feature = { name: string; worth: number; hours: number; changes: string[] };

function rows(text: string, what: string, columns: string[]): { line: number; cell: (c: string) => string }[] {
  const lines = text.replace(/^\ufeff/, "").split(/\r?\n/);
  const split = (l: string) => {
    if (l.includes("\t")) return l.split("\t").map((c) => c.trim());
    return [...l.matchAll(/(?:^|,)(?:"((?:[^"]|"")*)"|([^,]*))/g)].map((m) => (m[1] ?? m[2] ?? "").replace(/""/g, '"').trim());
  };
  const head = split(lines[0] ?? "").map((h) => h.toLowerCase());
  for (const c of columns) if (!head.includes(c)) throw new Error(`${what}, line 1: the column ${c} is missing`);
  const out = lines.flatMap((l, i) => {
    if (i === 0 || !l.trim()) return [];
    const cells = split(l);
    if (cells.length > head.length) throw new Error(`${what}, line ${i + 1}: ${cells.length} cells, the header has ${head.length}`);
    return [{ line: i + 1, cell: (c: string) => cells[head.indexOf(c)] ?? "" }];
  });
  if (!out.length) throw new Error(`${what}: there is no row below the header`);
  return out;
}

function number(text: string, where: string, max = 1e9): number {
  const n = Number(text.replace(/[$,]/g, ""));
  if (text === "" || !Number.isFinite(n) || n < 0 || n > max) throw new Error(`${where}: "${text}" should be a number from 0 to ${max}`);
  return n;
}

function once(names: string[], what: string) {
  const twice = names.find((n, i) => names.indexOf(n) !== i);
  if (twice) throw new Error(`${what}: ${twice} is listed twice`);
}

export function readApps(text: string): App[] {
  const weeks = ["fri_1", "fri_2", "fri_3", "fri_4"];
  const out = rows(text, "Apps", ["app", "version", ...weeks, "can_force"]).map(({ line, cell }) => {
    const app = cell("app"), version = cell("version");
    if (!app || !version || /\s/.test(app + version)) throw new Error(`Apps, line ${line}: app and version are needed, without spaces`);
    return { app, version, id: `${app} ${version}`, canForce: /^(yes|y|true|1)$/i.test(cell("can_force")),
      fridays: weeks.map((w) => number(cell(w), `Apps, line ${line}, ${w}`)) };
  });
  once(out.map((a) => a.id), "Apps");
  if (out.length > 60) throw new Error("Apps: 60 versions are the limit");
  return out;
}

export function readScreens(text: string): Screen[] {
  const out = rows(text, "Screens", ["operation", "screen", "share_of_sessions", "cost_per_failure"]).map(({ line, cell }) => ({
    operation: cell("operation"), screen: cell("screen") || cell("operation"),
    share: number(cell("share_of_sessions"), `Screens, line ${line}, share_of_sessions`, 1),
    cost: number(cell("cost_per_failure"), `Screens, line ${line}, cost_per_failure`),
  }));
  once(out.map((s) => s.operation), "Screens");
  return out;
}

export function readFeatures(text: string): Feature[] {
  const out = rows(text, "Features", ["feature", "worth_per_week", "bridge_hours", "changes"]).map(({ line, cell }) => {
    const changes = cell("changes").split(/\s+/).filter(Boolean);
    if (!cell("feature") || !changes.length) throw new Error(`Features, line ${line}: a name and at least one change are needed`);
    return { name: cell("feature"), changes, worth: number(cell("worth_per_week"), `Features, line ${line}, worth_per_week`),
      hours: number(cell("bridge_hours"), `Features, line ${line}, bridge_hours`) };
  });
  once(out.map((f) => f.name), "Features");
  if (out.length > 14) throw new Error("Features: 14 are the limit");
  return out;
}

/** Fridays from last Friday on until these versions together fall below `limit`, if each keeps falling at its pace. */
export function fridaysUntilBelow(series: number[][], limit: number): number | null {
  const pace = series.map((s) => {
    const first = s[0] ?? 0, last = s.at(-1) ?? 0;
    return { last, ratio: first > 0 ? Math.min(1, (last / first) ** (1 / (s.length - 1))) : 1 };
  });
  for (let n = 0; n <= 104; n++) if (pace.reduce((sum, p) => sum + p.last * p.ratio ** n, 0) < limit) return n;
  return null;
}
