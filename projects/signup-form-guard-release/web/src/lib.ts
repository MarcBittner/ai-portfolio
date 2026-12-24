export type Key = "hidden" | "fast" | "network" | "surge" | "address";
export const KEYS: Key[] = ["address", "network", "surge", "hidden", "fast"];
export type Pick = Record<Key, number | null>;
export interface Score { signups: number; sent: number; confirmed: number; complained: number; bounced: number; lost: number; unknown: number; complaintShare: number; bounceShare: number; ok: boolean; days: number }
export interface Reason { in: boolean; setting?: number; bad: number; lost: number; complaintShare: number; bounceShare: number; days: number }
export interface Guard { key: Key; name: string; what: string; days: number; alone: { setting: number; stopped: number; lost: number }[] }
export interface FormRow { id: number; name: string; signups: number; confirmed: number; badBefore: number; badAfter: number; lost: number }
export interface Answer {
  nothing: Score; advice: Pick; adviceScore: Score; reasons: Record<Key, Reason>; next: { days: number; pick: Pick; score: Score } | null;
  pick: Pick; pickScore: Score; guards: Guard[]; forms: FormRow[];
}
export interface SignupRow { at: string; network: string; address: string; seconds: number; outcome: string; state: string; guard: Key | null; inWindow: number; surge: number; forms: number }
export interface Detail { name: string; total: number; stopped: number; rows: SignupRow[] }
export interface Exception { form: number; name: string; network: string; at: string; confirmed: number; let_through: number; release_asked: boolean; held: number; handed: number; recorded: number; asked_again: number; accepted: number }
export interface Run {
  id: string; pick: Pick; step: number; steps: number; count: { signups: number; stopped: number; lost: number; sent: number; complained: number; bounced: number };
  guards: { guard: Key; n: number }[]; exceptions: Exception[]; held: { name: string; network: string; held: number; let_through: number; confirmed: number }[];
}
export interface Rules { days: number; complaints: number; bounces: number; giveUp: number; guardDays: Record<Key, number> }

export const START: Rules = { days: 4, complaints: 0.003, bounces: 0.02, giveUp: 0.08, guardDays: { hidden: 0.5, fast: 0.5, network: 1, surge: 2, address: 3 } };

/** Limits kept in the browser are used only when every number is still there. */
export function goodRules(r: unknown): r is Rules {
  const x = r as Rules | null;
  return !!x && [x.days, x.complaints, x.bounces, x.giveUp, ...KEYS.map((k) => x.guardDays?.[k])].every((n) => typeof n === "number" && Number.isFinite(n));
}

export const whole = (n: number) => Math.round(n).toLocaleString("en-US");
export const share = (n: number) => `${(n * 100).toFixed(2)}%`;
export const daysText = (n: number) => `${n.toLocaleString("en-US")} ${n === 1 ? "day" : "days"}`;
export const people = (n: number) => `${whole(n)} real ${Math.round(n) === 1 ? "person" : "people"}`;

export const NAMES: Record<Key, string> = {
  hidden: "Hidden field", fast: "Too fast to be typed", network: "Limit for one network", surge: "Check when a form surges", address: "One address, many forms",
};
export function settingText(key: Key, n: number): string {
  return { hidden: "On", fast: `Under ${n} seconds`, network: `More than ${n} in 10 minutes`, surge: `From ${n} times the usual hour`, address: `From form number ${n}` }[key];
}
export function pickText(p: Pick): string {
  const on = KEYS.filter((k) => p[k] !== null);
  const say = (k: Key, n: number) => ({
    hidden: "a hidden field", fast: `no form filled in under ${n} seconds`, network: `at most ${n} signups from one network in 10 minutes`,
    surge: `a check when a form gets ${n} times its usual signups in an hour`, address: `no email to an address typed into ${n} forms`,
  })[k];
  return on.length ? on.map((k) => say(k, p[k]!)).join(", and ") : "no guard";
}
export const same = (a: Pick, b: Pick) => KEYS.every((k) => a[k] === b[k]);

/** One sentence per guard, from the numbers of the replay. */
export function why(r: Reason): string {
  if (r.in) {
    const cost = r.lost >= 0.5 ? ` It turns away ${people(r.lost)}.` : " It turns away nobody real.";
    return `Without it, ${whole(r.bad)} more bad emails go out: ${share(r.complaintShare)} complaints, ${share(r.bounceShare)} bounces.${cost}`;
  }
  const parts = [];
  if (r.bad >= 1) parts.push(`stop ${whole(r.bad)} more bad emails`);
  if (r.lost >= 0.5) parts.push(`turn away ${whole(r.lost)} more real ${Math.round(r.lost) === 1 ? "person" : "people"}`);
  const effect = parts.length ? `On top of the advice it would ${parts.join(" and ")}.` : "On top of the advice it would change nothing.";
  return r.days > 0 ? `${effect} It needs ${daysText(r.days)} more than you have.` : effect;
}

/** What the guard saw when it stopped this signup. */
export function saw(r: SignupRow): string {
  switch (r.guard) {
    case "network": return `number ${r.inWindow} from this network in 10 minutes`;
    case "surge": return `form at ${r.surge} times its usual hour`;
    case "address": return `address typed into ${r.forms} forms in an hour`;
    case "hidden": return "hidden field was filled";
    case "fast": return `filled in ${r.seconds} seconds`;
    default: return "";
  }
}

export interface Own { forms: string[]; rows: [number, number, string, string, number, boolean, string][] }
const HEAD = ["time", "form", "network", "address", "seconds", "hidden", "result"];
export const MAX_ROWS = 5000;
const short = (s: string) => (s.length > 30 ? `${s.slice(0, 30)}…` : s);

function cells(line: string, sep: string): string[] {
  const out: string[] = [];
  let cell = "", quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (quoted) {
      if (c === '"' && line[i + 1] === '"') { cell += c; i++; } else if (c === '"') quoted = false; else cell += c;
    } else if (c === '"' && cell.trim() === "") { quoted = true; cell = ""; } else if (c === sep) { out.push(cell.trim()); cell = ""; } else cell += c;
  }
  return [...out, cell.trim()];
}

/** Reads the reader's table. Networks and addresses become numbers here, so the real ones never leave the browser. */
export function readOwn(text: string): Own {
  const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/);
  const first = lines.findIndex((l) => l.trim());
  if (first < 0) throw new Error("The table is empty.");
  const sep = [",", ";", "\t"].sort((a, b) => lines[first].split(b).length - lines[first].split(a).length)[0];
  const head = cells(lines[first], sep).map((h) => h.toLowerCase());
  const at = HEAD.map((h) => head.indexOf(h));
  const missing = HEAD.filter((_, i) => at[i] < 0);
  if (missing.length) throw new Error(`The first line needs these column names: ${HEAD.join(", ")}. Missing: ${missing.join(", ")}.`);
  const forms: string[] = [], rows: Own["rows"] = [];
  const codes = { n: new Map<string, string>(), a: new Map<string, string>() };
  const code = (kind: "n" | "a", v: string) => {
    const key = v.toLowerCase();
    if (!codes[kind].has(key)) codes[kind].set(key, `${kind === "n" ? "network" : "address"} ${codes[kind].size + 1}`);
    return codes[kind].get(key)!;
  };
  for (let i = first + 1; i < lines.length; i++) {
    if (!lines[i].trim()) continue;
    const c = cells(lines[i], sep);
    const [time, form, network, address, seconds, hidden, result] = at.map((x) => c[x] ?? "");
    const bad = (what: string): never => { throw new Error(`Line ${i + 1}: ${what}`); };
    const m = /^(\d{4})-(\d\d)-(\d\d)[ T](\d\d):(\d\d)(?::(\d\d))?(?:\.\d+)?Z?$/.exec(time);
    if (!m) bad(`the time “${short(time)}” is not like 2026-03-02 14:05.`);
    const [y, mo, d, h, mi, s] = m!.slice(1).map((x) => Number(x ?? 0));
    const t = Date.UTC(y, mo - 1, d, h, mi, s);
    if (new Date(t).getUTCDate() !== d || mo > 12 || h > 23 || mi > 59 || s > 59 || t < 0) bad(`the time “${time}” does not exist.`);
    if (!form) bad("the form has no name.");
    if (form.length > 80) bad("the name of the form is longer than 80 characters.");
    if (!network || !address) bad("network and address cannot be empty.");
    const sec = Number(seconds);
    if (seconds === "" || !Number.isFinite(sec) || sec < 0 || sec >= 100000) bad(`the seconds “${short(seconds)}” are not a number.`);
    const flag = { yes: true, no: false, true: true, false: false, "1": true, "0": false, "": false }[hidden.toLowerCase()];
    if (flag === undefined) bad(`hidden must be yes or no, not “${short(hidden)}”.`);
    const res = result.toLowerCase() || "none";
    if (!["confirmed", "none", "bounced", "complained"].includes(res)) bad(`the result “${short(result)}” is not confirmed, none, bounced or complained.`);
    let f = forms.indexOf(form);
    if (f < 0) f = forms.push(form) - 1;
    if (forms.length > 200) throw new Error("At most 200 forms at once.");
    rows.push([t / 1000, f, code("n", network), code("a", address), sec, flag!, res]);
    if (rows.length > MAX_ROWS) throw new Error(`At most ${whole(MAX_ROWS)} signups at once.`);
  }
  if (!rows.length) throw new Error("There is no signup under the column names.");
  return { forms, rows };
}

export const EXAMPLE = `time,form,network,address,seconds,hidden,result
2026-03-02 09:00,Choir news,home 1,anna,14,no,confirmed
2026-03-02 09:20,Choir news,home 2,ben,11,no,confirmed
2026-03-02 10:05,Choir news,home 3,carla,19,no,none
2026-03-02 11:00,Choir news,server,list 1,9,yes,bounced
2026-03-02 11:01,Choir news,server,list 2,8,yes,bounced
2026-03-02 11:02,Choir news,server,list 3,9,yes,none
2026-03-02 11:03,Choir news,server,list 4,7,yes,bounced
2026-03-02 11:04,Choir news,server,list 5,9,yes,bounced
2026-03-02 11:05,Choir news,server,list 6,8,yes,bounced
2026-03-02 11:06,Choir news,server,list 7,9,yes,bounced
2026-03-02 14:00,Garden club,home 4,dora,16,no,confirmed
2026-03-02 15:30,Garden club,home 5,emil,2.4,no,confirmed
2026-03-02 16:10,Garden club,home 6,finn,21,no,confirmed`;

export class Refused extends Error {
  constructor(message: string, readonly status = 0) { super(message); }
}
export async function call<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(path, { method, signal, headers: { "content-type": "application/json", accept: "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Refused("The server did not answer. Try again.");
  }
  const data = await reply.json().catch(() => null);
  if (!reply.ok || data === null) throw new Refused(data?.reason ?? "The server could not answer. Try again.", reply.status);
  return data as T;
}
