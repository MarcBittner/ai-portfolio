import { MILESTONES, milestoneName, type MilestoneId, type System } from "./model";

const COLUMNS = ["system", "needed by", "weeks before", "only if trial succeeds", "choose weeks", "build weeks", "validate weeks", "train weeks",
  "after", "license", "services", "exit fee", "stopgap", "stopgap per week", "stopgap weeks", "loss per week"] as const;

const quote = (v: string) => (/[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
export const toCsv = (systems: System[]) =>
  [COLUMNS.join(","), ...systems.map((s) => [s.name, milestoneName(s.need), s.lead, s.gated ? "yes" : "no", s.choose, s.build, s.validate, s.train,
    s.after.join("; "), s.license, s.services, s.exitFee ?? "", s.stopgap, s.stopgapCost, s.stopgapWeeks, s.loss].map((v) => quote(String(v))).join(","))].join("\n");

function cells(text: string): string[][] {
  // A sheet copied from a spreadsheet arrives with tabs.
  const sep = text.split("\n", 1)[0].includes("\t") ? "\t" : ",";
  const rows: string[][] = [[""]];
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    const row = rows[rows.length - 1];
    if (quoted) {
      if (c !== '"') row[row.length - 1] += c;
      else if (text[i + 1] === '"') { row[row.length - 1] += '"'; i++; }
      else quoted = false;
    } else if (c === '"' && row[row.length - 1] === "") quoted = true;
    else if (c === sep) row.push("");
    else if (c === "\n") rows.push([""]);
    else row[row.length - 1] += c;
  }
  return rows.map((r) => r.map((c) => c.trim())).filter((r) => r.some(Boolean));
}

/** Reads the pasted list, or says what is wrong and in which line. */
export function fromCsv(raw: string): { systems: System[]; errors: string[] } {
  const text = raw.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n").trim();
  if (!text) return { systems: [], errors: ["Paste a list first."] };
  const [head, ...rows] = cells(text);
  const at = COLUMNS.map((c) => head.findIndex((h) => h.toLowerCase() === c));
  const missing = COLUMNS.filter((_, i) => at[i] < 0);
  if (missing.length) return { systems: [], errors: [`The first line must name the columns. Missing: ${missing.join(", ")}.`] };
  if (rows.length > 200) return { systems: [], errors: [`The list has ${rows.length} lines. Paste fewer.`] };
  const errors: string[] = [];
  const systems = rows.map((r, n) => {
    const get = (c: (typeof COLUMNS)[number]) => r[at[COLUMNS.indexOf(c)]] ?? "";
    const where = `Line ${n + 2}${get("system") ? ` (${get("system").slice(0, 40)})` : ""}`;
    const num = (c: (typeof COLUMNS)[number]) => {
      const v = get(c).replace(/[$,\s]/g, "");
      if (v !== "" && /^\d+(\.\d+)?$/.test(v)) return Number(v);
      errors.push(`${where}: "${c}" must be a number, not "${get(c).slice(0, 20)}".`);
      return 0;
    };
    const need = MILESTONES.find(([id, label]) => [id, label.toLowerCase()].includes(get("needed by").toLowerCase()));
    if (!need) errors.push(`${where}: "needed by" must be one of: ${MILESTONES.map((m) => m[1]).join(", ")}.`);
    const yes = get("only if trial succeeds").toLowerCase();
    if (!["yes", "no"].includes(yes)) errors.push(`${where}: "only if trial succeeds" must be yes or no.`);
    return {
      name: get("system"), need: (need?.[0] ?? "launch") as MilestoneId, lead: num("weeks before"), gated: yes === "yes",
      choose: num("choose weeks"), build: num("build weeks"), validate: num("validate weeks"), train: num("train weeks"),
      after: get("after").split(";").map((a) => a.trim()).filter(Boolean),
      license: num("license"), services: num("services"), exitFee: get("exit fee") === "" ? null : num("exit fee"),
      stopgap: get("stopgap").slice(0, 120), stopgapCost: num("stopgap per week"), stopgapWeeks: num("stopgap weeks"), loss: num("loss per week"),
    };
  });
  return { systems, errors };
}
