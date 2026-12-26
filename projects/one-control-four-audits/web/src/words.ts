import type { Answer, Book, Cell, Control, Option, Pull, RegimeId, Span, State, Verdict } from "./types";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const day = (iso: string): string => `${Number(iso.slice(8))} ${MONTHS[Number(iso.slice(5, 7)) - 1]}`;
export const dayYear = (iso: string): string => `${day(iso)} ${iso.slice(0, 4)}`;
export const and = (list: string[]): string => (list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}`);
export const plural = (n: number, one: string, many = `${one}s`): string => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
export const SHORT: Record<RegimeId, string> = { soc2: "SOC 2", iso: "ISO 27001", fedramp: "FedRAMP", cmmc: "CMMC" };
export const audits = (ids: RegimeId[]): string => and(ids.map((r) => SHORT[r]));

export const controlOf = (b: Book, id: string) => b.controls.find((c) => c.id === id)!;
export const systemOf = (b: Book, id: string) => b.systems.find((s) => s.id === id)!;
export const regimeOf = (b: Book, id: RegimeId) => b.regimes.find((r) => r.id === id)!;
export const amount = (c: Control, v: number): string => `${v.toLocaleString("en-US")}${c.unit === "%" ? "%" : c.unit ? ` ${c.unit}` : ""}`;
export const wants = (c: Control, limit: number): string => `${c.more_is_better ? "at least" : "at most"} ${amount(c, limit)}`;
export const passes = (c: Control, r: RegimeId, v: number): boolean => { const t = c.tests[r]!; return c.more_is_better ? v >= t.limit : v <= t.limit; };

/** Reads "1,000" as a thousand and "99,5" as 99.5. Null when it is no number the book can hold. */
export function numberIn(text: string, max: number, whole = false): number | null {
  const t = text.trim(), n = Number(/^\d{1,3}(,\d{3})+(\.\d+)?$/.test(t) ? t.replaceAll(",", "") : t.replace(",", "."));
  return /^[\d.,]+$/.test(t) && Number.isFinite(n) && n <= max && (!whole || Number.isInteger(n)) ? n : null;
}
export const most = (c: Control): number => (c.unit === "%" ? 100 : 1_000_000);

const spans = (cell: Cell): Span[] => cell.systems.flatMap((s) => s.windows);
const earliest = (list: Span[]): string => list.map((w) => w.last).sort()[0];

/** The few words in one square of the grid. */
export function square(cell: Cell): { text: string; tone: State } {
  const of = (s: State) => spans(cell).filter((w) => w.state === s);
  switch (cell.state) {
    case "na": return { text: "not asked", tone: "na" };
    case "ok": return { text: "proven", tone: "ok" };
    case "collect": return { text: `export by ${day(earliest(of("collect")))}`, tone: "collect" };
    case "unknown": return { text: "nobody looked", tone: "unknown" };
    case "fix": return { text: `fix by ${day(earliest(of("fix")))}`, tone: "fix" };
    case "missed": return { text: "stays an exception", tone: "missed" };
    case "open": return { text: cell.regime === "soc2" ? "will be an exception" : "still open on the day", tone: "open" };
  }
}

/** The first sentence of the page. An audit with a control that nobody has looked at is not called safe. */
export function headline(b: Book, verdicts: Verdict[]): string {
  const stopped = verdicts.filter((v) => v.go === "no"), unseen = verdicts.filter((v) => v.go === "unseen");
  const out: string[] = [];
  if (stopped.length) out.push(`${and(stopped.map((v) => `${SHORT[v.regime]} on ${day(regimeOf(b, v.regime).date)}`))} should not go ahead as planned.`);
  if (unseen.length) out.push(`${audits(unseen.map((v) => v.regime))} cannot be judged yet: some controls have no reading.`);
  return out.join(" ") || "All four audits can go ahead on these dates.";
}

/** Warns when the tightest fix has less than a week in hand. */
export function tight(b: Book, s?: { days: number; controls: string[] } | null): string {
  if (!s || s.days >= 7) return "";
  const what = and(s.controls.map((id) => controlOf(b, id).name)), one = s.controls.length === 1;
  return s.days ? `Only ${plural(s.days, "day")} to spare: ${what}.` : `No day to spare: ${what} ${one ? "is" : "are"} ready on the day itself.`;
}

export function title(b: Book, v: Verdict): string {
  const names = (ids: string[]) => and(ids.map((id) => controlOf(b, id).name));
  switch (v.go) {
    case "yes": return "On course";
    case "fix": return `On course if ${v.fixes.length === 1 ? "one fix lands" : `${v.fixes.length} fixes land`} in time`;
    case "unseen": return `Cannot be told: nobody has looked at ${names(v.unseen)}`;
    case "no": return "Do not go on this date";
    case "plan": return v.regime === "soc2" ? `Goes on, with ${plural(v.short.length, "exception")}` : v.regime === "iso" ? `Goes on, with ${plural(v.short.length, "nonconformity", "nonconformities")}` : `Goes on, with ${plural(v.short.length, "item")} on the plan`;
  }
}

export function reason(b: Book, a: Answer, v: Verdict): string {
  const names = (ids: string[]) => and(ids.map((id) => controlOf(b, id).name));
  const out: string[] = [];
  if (v.blockers.length) {
    out.push(v.regime === "cmmc"
      ? `${names(v.blockers)} will still be open, and ${v.blockers.length === 1 ? "it" : "they"} may not wait on a plan of action.`
      : `${names(v.blockers)} will still be an open high risk.`);
  }
  const rest = v.short.filter((id) => !v.blockers.includes(id));
  if (rest.length) out.push(v.regime === "soc2" ? `${names(rest)}: a test in the period was missed or failed. Later work cannot take that out of the report.` : v.regime === "iso" ? `${names(rest)}: needs a corrective action.` : `${names(rest)} ${rest.length === 1 ? "goes" : "go"} on the plan of action.`);
  if (v.regime === "cmmc" && v.score !== undefined) {
    out.push(`Score on the day: ${v.score} of 110${v.score < 88 ? ", below the 88 a plan needs" : ""}.`);
  }
  if (v.fixes.length) out.push(`Must be fixed first: ${names(v.fixes)}.`);
  if (tight(b, v.spare)) out.push(tight(b, v.spare));
  const due = a.calendar.list.filter((p) => p.serves.includes(v.regime)).length;
  if (due) out.push(`${plural(due, "export")} still to come.`);
  return out.join(" ") || "Every control it asks for is proven for the day.";
}

export function optionTitle(b: Book, r: RegimeId, o: Option): string {
  if (o.kind === "scope") return `Take ${systemOf(b, o.system!).name} out of the ${SHORT[r]} boundary`;
  if (o.kind === "date") return `Move ${SHORT[r]} to ${dayYear(o.day!)}`;
  return `Get ${and(o.fixes!.map((f) => controlOf(b, f.control).name))} fixed in ${o.fixes![0].days} days`;
}

export function optionNote(b: Book, r: RegimeId, o: Option): string {
  const parts: string[] = [];
  if (o.kind === "scope") parts.push(r === "cmmc" ? "Holds only if no CUI is stored, processed or sent there, and it does not protect a system that has CUI." : "Holds only if no federal data goes there, and nothing in the boundary depends on it.");
  if (o.kind === "date") parts.push(`${plural(o.weeks!, "week")} later. The first Monday that works if the fixes start today.`);
  if (o.kind === "faster") parts.push(`The owner's estimate: ${and(o.fixes!.map((f) => `${f.planned} days for ${controlOf(b, f.control).name}`))}. Ask what it would take.`);
  parts.push(o.short.length ? `Left for the plan: ${and(o.short.map((id) => controlOf(b, id).name))}.` : "Nothing is left open on the day.");
  if (tight(b, o.spare)) parts.push(tight(b, o.spare));
  if (o.score !== null) parts.push(`Score ${o.score} of 110.`);
  parts.push(o.pulls === 0 ? "The number of exports stays the same." : `${plural(Math.abs(o.pulls), "export")} ${o.pulls > 0 ? "more" : "fewer"}.`);
  return parts.join(" ");
}

export function applyOption(b: Book, r: RegimeId, o: Option): Book {
  if (o.kind === "scope") return { ...b, systems: b.systems.map((s) => (s.id === o.system ? { ...s, scope: s.scope.filter((x) => x !== r) } : s)) };
  if (o.kind === "date") return { ...b, regimes: b.regimes.map((x) => (x.id === r ? { ...x, date: o.day! } : x)) };
  return { ...b, controls: b.controls.map((c) => { const f = o.fixes!.find((x) => x.control === c.id); return f ? { ...c, fix_days: Math.min(c.fix_days, f.days) } : c; }) };
}

/** The one limit that satisfies every audit asking about this system. */
export function strictest(b: Book, c: Control, system: string): { limit: number; by: RegimeId[]; asked: RegimeId[] } | null {
  const asked = systemOf(b, system).scope.filter((r) => c.tests[r]);
  if (!asked.length) return null;
  const limits = asked.map((r) => c.tests[r]!.limit);
  const limit = c.more_is_better ? Math.max(...limits) : Math.min(...limits);
  return { limit, by: asked.filter((r) => c.tests[r]!.limit === limit), asked };
}

export function newest(b: Book, control: string, system: string) {
  return b.evidence.filter((e) => e.control === control && e.system === system).reduce<Book["evidence"][number] | null>((best, e) => (!best || e.date >= best.date ? e : best), null);
}

/** One answer that is true for whoever asks: the figure, its date, and which limits it meets. */
export function oneAnswer(b: Book, c: Control, system: string): string {
  const s = systemOf(b, system), s1 = strictest(b, c, system), e = newest(b, c.id, system);
  if (!s1) return `${s.name}: no audit asks for this here.`;
  if (!e) return `${s.name}: no reading yet. Say so, and give a date.`;
  const good = s1.asked.filter((r) => passes(c, r, e.value)), bad = s1.asked.filter((r) => !good.includes(r));
  const start = `${s.name}: ${amount(c, e.value)} on ${dayYear(e.date)}.`;
  if (!bad.length) return `${start} Meets ${s1.asked.length === 1 ? `the limit of ${audits(s1.asked)}` : `the strictest limit, ${wants(c, s1.limit)} (${audits(s1.by)}), so it meets ${audits(s1.asked)}`}.`;
  return `${start} ${good.length ? `Meets ${audits(good)}, not ${audits(bad)}` : `Does not meet ${audits(bad).replace(/ and (?=[^,]*$)/, " or ")}`}. Hold it to ${wants(c, s1.limit)}.`;
}

const safe = (v: string | number): string => { const s = String(v); const t = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s; return /[",\n]/.test(t) ? `"${t.replaceAll('"', '""')}"` : t; };
export const calendarCsv = (b: Book, list: Pull[]): string =>
  ["ask on,earliest,latest,owner,control,measure,system,serves,hours", ...list.map((p) => [p.day, p.from, p.to, p.owner, controlOf(b, p.control).name, controlOf(b, p.control).measure, systemOf(b, p.system).name, p.serves.map((r) => SHORT[r]).join(" + "), p.hours].map(safe).join(","))].join("\n");

export function note(b: Book, a: Answer): string {
  const lines = [`Audit position on ${dayYear(b.as_of)}`, ""];
  for (const v of a.verdicts) {
    const r = regimeOf(b, v.regime);
    lines.push(`${r.name}, ${v.regime === "soc2" ? "period ends" : "assessment"} ${dayYear(r.date)}: ${title(b, v)}. ${reason(b, a, v)}`);
  }
  const stop = a.verdicts.filter((v) => v.go === "no");
  if (stop.length) {
    lines.push("", "Decision needed:");
    for (const v of stop) {
      lines.push(`- ${SHORT[v.regime]}: ${v.options.length ? `one of these. ${v.options.map((o, i) => `(${i + 1}) ${optionTitle(b, v.regime, o)}.`).join(" ")}` : "no single change lets it go ahead."}`);
    }
  }
  const exposed = a.cells.filter((c) => c.state === "open" || c.state === "missed");
  const list = (heading: string, some: Cell[]) => {
    if (!some.length) return;
    lines.push("", heading);
    for (const c of some) {
      const where = c.systems.filter((s) => s.state === c.state).map((s) => systemOf(b, s.system));
      lines.push(`- ${controlOf(b, c.control).name} on ${and(where.map((s) => s.name))} (${and([...new Set(where.map((s) => s.owner))])}), ${SHORT[c.regime]}: ${c.consequence}.`);
    }
  };
  list("High risk, for the Audit Committee to accept or refuse:", exposed.filter((c) => controlOf(b, c.control).risk === "high"));
  list("Moderate or low risk, for the head of security to accept:", exposed.filter((c) => controlOf(b, c.control).risk !== "high"));
  lines.push("", `Evidence: ${plural(a.calendar.shared, "export")} from now on instead of ${a.calendar.separate}, because one export serves each audit whose window is open.`);
  return lines.join("\n");
}
