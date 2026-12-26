import type { Item, Kind, Scenario } from "./types";

const HEAD = ["Name", "Kind", "Date", "Prescriptions a week", "Ramp weeks", "Margin", "Cost per week late", "Raises step",
  "Raises limit by", "Cuts upkeep of", "Upkeep cut", "Test result %", "Most people", "Test weeks", "After"];
const KINDS: Kind[] = ["launch", "fix", "legal"];

function cells(text: string): string[][] {
  const sep = text.split("\n")[0].includes("\t") ? "\t" : ",";
  const rows: string[][] = [[]];
  let cell = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { cell += c; i++; }
      else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"' && !cell) quoted = true;
    else if (c === sep || c === "\n") {
      rows[rows.length - 1].push(cell.trim());
      cell = "";
      if (c === "\n") rows.push([]);
    } else if (c !== "\r") cell += c;
  }
  rows[rows.length - 1].push(cell.trim());
  return rows.filter((r) => r.some(Boolean));
}

const heads = (s: Scenario) => [...HEAD, ...s.teams.map((t) => `Effort: ${t.name}`), ...s.steps.map((t) => `Uses: ${t.name}`)];

export function toText(s: Scenario): string {
  const named = (list: { id: string; name: string }[], id?: string | null) => list.find((x) => x.id === id)?.name ?? "";
  const rows = s.items.map((i) => {
    const l = i.kind === "launch", f = i.kind === "fix";
    return [i.name, i.kind, i.due ?? "", l ? i.volume : "", l ? i.ramp_weeks : "", l ? i.margin : "", l ? i.delay_cost : "",
      f ? named(s.steps, i.step) : "", f && i.step ? i.gain : "", f ? named(s.teams, i.upkeep_team) : "",
      f && i.upkeep_team ? i.upkeep_cut : "", i.tested_pct ?? "", i.max_people, i.test_weeks,
      (i.after ?? []).map((a) => named(s.items, a)).join("; "),
      ...s.teams.map((t) => i.effort[t.id] ?? ""), ...s.steps.map((t) => (l ? i.shares?.[t.id] ?? 0 : ""))];
  });
  return [heads(s), ...rows].map((r) => r.map((c) => String(c ?? "").replace(/[\t\n]/g, " ")).join("\t")).join("\n");
}

/** Reads a pasted list. Throws an Error with one sentence naming the line and the column that is wrong. */
export function fromText(text: string, s: Scenario): Item[] {
  const [head, ...rows] = cells(text.trim());
  if (!head || !rows.length) throw new Error("Paste a header line and at least one line of work.");
  if (rows.length > 20) throw new Error(`The list has ${rows.length} lines. This tool takes up to 20.`);
  const col = new Map(head.map((h, i) => [h.toLowerCase(), i]));
  for (const h of ["Name", "Kind"]) if (!col.has(h.toLowerCase())) throw new Error(`The header line has no column "${h}".`);
  const known = heads(s).map((h) => h.toLowerCase());
  const odd = head.find((h) => h && !known.includes(h.toLowerCase()));
  if (odd) throw new Error(`The column "${odd}" is not known. Press "Show my list as text" to see the names.`);
  const slug = (n: string) => n.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 34) || "item";
  const ids: string[] = [];
  const names = rows.map((r) => r[col.get("name")!] ?? "");
  names.forEach((n) => {
    let id = s.items.find((i) => i.name === n)?.id ?? slug(n);
    for (let k = 2; ids.includes(id); k++) id = `${slug(n)}-${k}`;
    ids.push(id);
  });
  return rows.map((r, n) => {
    const line = `Line ${n + 2}`;
    const at = (h: string) => r[col.get(h.toLowerCase()) ?? -1] ?? "";
    const value = (h: string, none: number) => {
      const t = at(h).replace(/[$%\s,]/g, "");
      if (!t) return none;
      if (!/^-?\d+(\.\d+)?$/.test(t)) throw new Error(`${line}, "${h}": "${at(h)}" is not a number.`);
      return Number(t);
    };
    const pick = (h: string, list: { id: string; name: string }[]) => {
      if (!at(h)) return null;
      const hit = list.find((x) => x.name.toLowerCase() === at(h).toLowerCase());
      if (!hit) throw new Error(`${line}, "${h}": "${at(h)}" is not in the list of names.`);
      return hit.id;
    };
    const kind = at("Kind").toLowerCase() as Kind;
    if (!names[n]) throw new Error(`${line} has no name.`);
    if (!KINDS.includes(kind)) throw new Error(`${line}, "Kind": write launch, fix or legal.`);
    if (kind !== "fix" && !/^\d{4}-\d\d-\d\d$/.test(at("Date"))) throw new Error(`${line}, "Date": write it like 2027-03-01.`);
    const effort: Record<string, number> = {}, shares: Record<string, number> = {};
    s.teams.forEach((t) => { const v = value(`Effort: ${t.name}`, 0); if (v) effort[t.id] = v; });
    s.steps.forEach((t) => { shares[t.id] = value(`Uses: ${t.name}`, 100); });
    const item: Item = {
      id: ids[n], name: names[n], kind, effort, max_people: value("Most people", 8), test_weeks: value("Test weeks", 0),
      after: at("After").split(";").map((x) => x.trim()).filter(Boolean).map((a) => {
        const k = names.findIndex((x) => x.toLowerCase() === a.toLowerCase());
        if (k < 0) throw new Error(`${line}, "After": "${a}" is not in the list.`);
        return ids[k];
      }),
    };
    if (kind !== "fix") item.due = at("Date");
    if (kind === "launch") Object.assign(item, { volume: value("Prescriptions a week", 0), ramp_weeks: value("Ramp weeks", 1),
      margin: value("Margin", 0), delay_cost: value("Cost per week late", 0), shares });
    if (kind === "fix") Object.assign(item, { step: pick("Raises step", s.steps), gain: value("Raises limit by", 0),
      upkeep_team: pick("Cuts upkeep of", s.teams), upkeep_cut: value("Upkeep cut", 0),
      tested_pct: at("Test result %") ? value("Test result %", 0) : null });
    return item;
  });
}
