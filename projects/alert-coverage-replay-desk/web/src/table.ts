import { DAY, SEVERITIES, covered, type Alert, type Desk, type Log, type Severity } from "./model";

export const MAX_ALERTS = 40_000;
const COLUMNS = ["time", "rule", "severity", "minutes", "real", "agent"] as const;
const quote = (v: string) => (/[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);

export const toCsv = (log: Log) =>
  [COLUMNS.join(","), ...log.alerts.map((a) => [new Date(Date.parse(log.start + "T00:00:00Z") + a.at * 60_000).toISOString().slice(0, 16) + "Z",
    quote(a.rule), a.severity, a.minutes, a.real ? "yes" : "no", a.agent].join(","))].join("\n");

function split(line: string, sep: string): string[] {
  const out = [""];
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (quoted) {
      if (c !== '"') out[out.length - 1] += c;
      else if (line[i + 1] === '"') { out[out.length - 1] += '"'; i++; }
      else quoted = false;
    } else if (c === '"' && out[out.length - 1] === "") quoted = true;
    else if (c === sep) out.push("");
    else out[out.length - 1] += c;
  }
  return out.map((c) => c.trim());
}

/** Reads an alert log, or says which line is wrong and why. */
export function fromCsv(raw: string): { log: Log | null; errors: string[] } {
  const lines = raw.replace(/^\uFEFF/, "").split(/\r\n?|\n/);
  while (lines.length && !lines[lines.length - 1].trim()) lines.pop();
  if (!lines.length) return { log: null, errors: ["Paste a log first."] };
  const sep = lines[0].includes("\t") ? "\t" : ",";
  const head = split(lines[0], sep).map((h) => h.toLowerCase());
  const at = COLUMNS.map((c) => head.indexOf(c));
  const missing = COLUMNS.filter((c, i) => at[i] < 0 && c !== "agent");
  if (missing.length) return { log: null, errors: [`The first line must name the columns ${COLUMNS.join(", ")}. Missing: ${missing.join(", ")}.`] };
  if (lines.length - 1 > MAX_ALERTS) return { log: null, errors: [`The log has ${(lines.length - 1).toLocaleString("en-US")} alerts. The limit is ${MAX_ALERTS.toLocaleString("en-US")}.`] };
  const errors: string[] = [];
  const rows: (Alert & { ms: number })[] = [];
  lines.slice(1).forEach((line, n) => {
    if (!line.trim() || errors.length > 20) return;
    const cell = split(line, sep);
    const get = (i: number) => (at[i] < 0 ? "" : (cell[at[i]] ?? ""));
    const where = `Line ${n + 2}`;
    const bad = (text: string) => errors.push(`${where}: ${text}`);
    const [time, rule, severity, minutes, real, agent] = [get(0), get(1).slice(0, 80), get(2).toLowerCase(), get(3), get(4).toLowerCase(), get(5).toLowerCase()];
    const iso = /^\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:?\d\d)?$/.test(time);
    // A time without a zone is read as UTC, not as the reader's own clock.
    const ms = iso ? Date.parse(time.replace(" ", "T") + (/(Z|[+-]\d\d:?\d\d)$/.test(time) ? "" : "Z")) : NaN;
    if (Number.isNaN(ms)) return bad(`"time" must look like 2026-11-02T04:35Z, not "${time.slice(0, 25)}".`);
    if (!rule) return bad(`"rule" is empty.`);
    if (!SEVERITIES.includes(severity as Severity)) return bad(`"severity" must be ${SEVERITIES.join(", ")}, not "${severity.slice(0, 15)}".`);
    if (!/^\d+(\.\d+)?$/.test(minutes) || Number(minutes) < 1 || Number(minutes) > 600) return bad(`"minutes" must be a number from 1 to 600, not "${minutes.slice(0, 15)}".`);
    if (!["yes", "no"].includes(real)) return bad(`"real" must be yes or no.`);
    if (!["", "harmless", "escalate"].includes(agent)) return bad(`"agent" must be harmless, escalate or empty.`);
    rows.push({ ms, at: 0, rule, severity: severity as Severity, minutes: Math.round(Number(minutes)), real: real === "yes", agent: agent as Alert["agent"] });
  });
  if (errors.length) return { log: null, errors };
  if (!rows.length) return { log: null, errors: ["The log has no alerts."] };
  rows.sort((a, b) => a.ms - b.ms);
  const start = new Date(rows[0].ms).toISOString().slice(0, 10);
  const zero = Date.parse(start + "T00:00:00Z");
  const days = Math.floor((rows[rows.length - 1].ms - zero) / (DAY * 60_000)) + 1;
  if (days > 62) return { log: null, errors: [`The log covers ${days} days. The limit is 62.`] };
  return { log: { start, days, alerts: rows.map(({ ms, ...a }) => ({ ...a, at: Math.floor((ms - zero) / 60_000) })) }, errors: [] };
}

const whole = (v: number, low: number, high: number) => Number.isInteger(v) && v >= low && v <= high;
export function deskFaults(d: Desk): string[] {
  const out: string[] = [];
  for (const s of d.sites) {
    try { new Intl.DateTimeFormat("en", { timeZone: s.zone }); } catch { out.push(`${s.name}: "${s.zone}" is no time zone. Use a name such as Asia/Kolkata.`); }
    if (!(s.hireCost >= 0 && s.hireCost <= 1e7)) out.push(`${s.name}: the cost of one hire must be from 0 to 10 million.`);
  }
  for (const s of d.shifts) {
    if (!whole(s.start, 0, DAY - 1)) out.push(`${s.name}: enter a start time.`);
    if (!whole(s.length, 60, DAY)) out.push(`${s.name}: the length must be from 1 to 24 hours.`);
    if (!whole(s.weekday, 0, 200) || !whole(s.weekend, 0, 200)) out.push(`${s.name}: people must be a whole number from 0 to 200.`);
  }
  if (!d.shifts.some((s) => s.weekday + s.weekend > 0)) out.push("Nobody works on any shift.");
  const shiftsRead = !out.length;
  for (const w of d.work) {
    if (!whole(w.start, 0, DAY - 1)) out.push(`${w.name}: enter a start time.`);
    else if (!whole(w.length, 5, DAY)) out.push(`${w.name}: the length must be from 5 minutes to 24 hours.`);
    else if (!whole(w.people, 0, 200)) out.push(`${w.name}: people must be a whole number from 0 to 200.`);
    else if (shiftsRead && w.people > 0 && !covered(d, w)) out.push(`${w.name}: no shift in ${w.site} covers this whole time.`);
  }
  for (const s of SEVERITIES) {
    if (!whole(d.limits[s], 1, 10 * DAY)) out.push(`${s}: the limit must be at least 1 minute.`);
    if (!(d.target[s] >= 0 && d.target[s] <= 1)) out.push(`${s}: the target must be from 0 to 100%.`);
  }
  if (!(d.missLimit >= 0.001 && d.missLimit <= 0.2)) out.push("The limit for real alerts closed by the agent must be from 0.1% to 20%.");
  if (!whole(d.sample, 2, 1000)) out.push("The sample must be one in 2 to one in 1,000.");
  if (!(d.agentPrice >= 0 && d.agentPrice <= 1000)) out.push("The price for each alert the agent closes must be from 0 to 1,000 dollars.");
  return out;
}
