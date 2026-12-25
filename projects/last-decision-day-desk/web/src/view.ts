import { type Best, best, chain, dateOf, type Event, indexOf, type Initiative, lastDays, lateness, type Option, type Plan, run, type Task } from "./engine";

export interface State {
  plan: Plan;
  events: Event[];
  today: number;
  /** The dates lost by letting the last week go by. */
  lost: string[];
  /** The visitor's own program, not the sample. */
  own?: boolean;
}

const WEEKDAY = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function parts(iso: string): { weekday: string; day: string; month: string } {
  const d = new Date(iso + "T00:00:00Z");
  return { weekday: WEEKDAY[d.getUTCDay()], day: String(d.getUTCDate()), month: MONTH[d.getUTCMonth()] };
}
export function day(iso: string): string {
  const p = parts(iso);
  return `${p.weekday} ${p.day} ${p.month}`.replace(/ /g, "\u00a0");
}
export const at = (s: State, index: number) => day(dateOf(s.plan.start, index));

export function money(k: number): string {
  const abs = Math.abs(k);
  return `${k < 0 ? "-" : ""}$${abs >= 999.5 ? `${(abs / 1000).toFixed(1)}M` : `${Math.round(abs)}k`}`;
}
export const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;

export interface Ask {
  option: Option;
  /** Last day that keeps a date, or today when it can only shorten a delay. */
  last: number;
  holds: boolean;
  saves: { initiative: Initiative; days: number; cost_k: number }[];
}

export interface Picture {
  finish: Map<string, number>;
  late: Map<string, number>;
  best: Best;
  asks: Ask[];
  /** Late now, on time with the asks. */
  saved: Initiative[];
  /** Late even with them, and not launched yet. */
  slipping: Initiative[];
}

export function picture(s: State): Picture {
  const { plan, events, today } = s;
  const late = lateness(plan, events);
  const b = best(plan, events, today);
  const days = lastDays(plan, events, b.options, today);
  const asks = b.options.map((id): Ask => {
    const rest = lateness(plan, [...events, ...b.options.filter((o) => o !== id).map((o) => ({ kind: "decide" as const, option: o, day: today }))]);
    const last = days.get(id) ?? null;
    return {
      option: plan.options.find((o) => o.id === id)!,
      last: last ?? today,
      holds: last !== null,
      saves: plan.initiatives.filter((i) => rest.get(i.id)! > Math.max(0, b.late.get(i.id)!))
        .map((i) => {
          const days = rest.get(i.id)! - Math.max(0, b.late.get(i.id)!);
          return { initiative: i, days, cost_k: (days * i.weekly_k) / 5 };
        }),
    };
  }).sort((x, y) => x.last - y.last || y.saves.reduce((n, v) => n + v.cost_k, 0) - x.saves.reduce((n, v) => n + v.cost_k, 0));
  const missing = plan.initiatives.filter((i) => late.get(i.id)! > 0);
  const finish = run(plan, events);
  return {
    finish, late, best: b, asks,
    saved: missing.filter((i) => b.late.get(i.id)! <= 0), slipping: missing.filter((i) => b.late.get(i.id)! > 0 && finish.get(i.launch)! >= today),
  };
}

export function headline(s: State, p: Picture): { title: string; sub: string } {
  const all = s.plan.initiatives.length;
  const green = s.plan.initiatives.filter((i) => i.reported === "green").length;
  const late = s.plan.initiatives.filter((i) => p.late.get(i.id)! > 0);
  const miss = late.length;
  const past = late.filter((i) => indexOf(s.plan.start, i.commit) < s.today).length;
  const their = (n: number) => `${n === 1 ? "its" : "their"} date`;
  const news = miss === 0 ? "All make their date." : past === 0 ? `${miss} will miss ${their(miss)}.`
    : `${past} missed ${their(past)}${miss > past ? `, ${miss - past} more will` : ""}.`;
  const title = `${green} of ${plural(all, "initiative")} report${all === 1 ? "s" : ""} green. ${news}`;
  if (miss === 0) return { title, sub: "No decision is needed today." };
  if (!p.saved.length && !p.slipping.length) return { title, sub: "All of them have launched, late." };
  if (!p.asks.length) return { title, sub: "No decision that is still open is worth its cost. Give the new dates now." };
  const less = p.slipping.filter((i) => p.best.late.get(i.id)! < p.late.get(i.id)!).length;
  const saved = p.saved.length ? `${p.saved.length} can still be saved` : "";
  const shorter = less ? (saved ? ` and ${less} made less late` : `${less} can be made less late`) : "";
  const due = p.asks[0].last === s.today ? "today" : `by ${at(s, p.asks[0].last)}`;
  return { title, sub: `${saved}${shorter}, with ${plural(p.asks.length, "decision")}. ${p.asks.length === 1 ? "It" : "The first"} is due ${due}.` };
}

const lower = (t: string) => t.charAt(0).toLowerCase() + t.slice(1);

/** Dates that could be kept in the earlier state and cannot in the later one, with the day that went by. */
export function lostSince(before: State, after: State): string[] {
  const a = picture(before), b = picture(after);
  return a.saved.filter((i) => b.slipping.some((x) => x.id === i.id)).map((i) => {
    const ask = a.asks.find((x) => x.holds && x.last < after.today && x.saves.some((y) => y.initiative.id === i.id));
    return `${i.name} can no longer be on time.${ask ? ` The last day was ${at(before, ask.last)}: ${lower(ask.option.label)}.` : ""}`;
  });
}

/** Days a task needs beyond what was first agreed, news included. */
export function overrun(s: State, t: Task): number {
  return t.days - t.was + s.events.reduce((n, e) => n + (e.kind === "news" && e.task === t.id && e.add > -90 ? e.add : 0), 0);
}

/** The task on the launch's chain that has grown most: the one to talk about. */
export function cause(s: State, i: Initiative): Task | null {
  const tasks = chain(s.plan, s.events, i.id).filter((t) => overrun(s, t) > 0);
  return tasks.sort((a, b) => overrun(s, b) - overrun(s, a))[0] ?? null;
}

export function causeText(s: State, i: Initiative): string {
  const t = cause(s, i);
  if (!t) return "The planned work is longer than the date allows.";
  const other = t.initiative !== i.id ? s.plan.initiatives.find((x) => x.id === t.initiative)!.name : "";
  return `${t.team} needs ${plural(overrun(s, t), "more day")} for "${t.name}"${other ? `, part of ${other}` : ""}.`;
}

/** Why an open decision is not on the list. */
export function whyNot(s: State, p: Picture, o: Option): string {
  const used = o.uses && s.plan.options.find((x) => x.uses === o.uses && x.id !== o.id
    && (p.best.options.includes(x.id) || s.events.some((e) => e.kind === "decide" && e.option === x.id)));
  if (used) return `It needs ${o.uses}, and that is for: ${lower(used.label)}.`;
  const events = [...s.events, { kind: "decide" as const, option: o.id, day: s.today }];
  const now = p.late, then = lateness(s.plan, events);
  const gain = s.plan.initiatives.reduce((n, i) => n + ((Math.max(0, now.get(i.id)!) - Math.max(0, then.get(i.id)!)) * i.weekly_k) / 5, 0);
  if (gain <= 0) return "Taken alone today, it does not move a launch.";
  if (gain <= o.cost_k) return `It costs ${money(o.cost_k)} and avoids ${money(gain)} of delay. Better to give the new date.`;
  return "Another set of decisions brings more.";
}

export function message(s: State, a: Ask): string {
  const saves = a.saves.map((x) => `${x.initiative.name} (${plural(x.days, "working day")}, ${money(x.cost_k)})`).join(" and ");
  const task = s.plan.tasks.find((t) => t.id === a.option.task)!;
  return [
    `To: ${a.option.decider}`, "",
    `I need one decision from you by ${at(s, a.last)}: ${lower(a.option.label)}.`, "",
    `It is about "${task.name}" (${task.team}). Without it we lose time on ${saves}.`,
    `It costs ${money(a.option.cost_k)}. ${a.holds ? `After ${at(s, a.last)} it no longer saves the date.` : "It cannot save the date any more, but it makes the delay shorter."}`, "", "Can you say yes or no by then?",
  ].join("\n").replace(/\u00a0/g, " ");
}

/** The date to give for a launch that will be late even with the decisions asked for. */
export function newDate(s: State, p: Picture, i: Initiative): string {
  return `${day(i.commit)} becomes ${at(s, indexOf(s.plan.start, i.commit) + p.best.late.get(i.id)!)}`;
}

export function report(s: State, p: Picture): string {
  const h = headline(s, p);
  const out = [`Program report, ${at(s, s.today)}`, "", h.title, h.sub, ""];
  if (p.asks.length) out.push("Decisions needed:", ...p.asks.map((a) => `- by ${at(s, a.last)}, ${a.option.decider}: ${a.option.label}. ${a.holds ? "Saves" : "Shortens the delay of"} ${a.saves.map((x) => x.initiative.name).join(", ")}.`), "");
  if (p.slipping.length) out.push("New dates to give now:", ...p.slipping.map((i) => `- ${i.name}: ${newDate(s, p, i)}. ${causeText(s, i)}`), "");
  const done = s.events.flatMap((e) => (e.kind === "decide" ? [`- ${at(s, e.day)}: ${s.plan.options.find((o) => o.id === e.option)!.label}`] : []));
  if (done.length) out.push("Decided:", ...done, "");
  const fine = s.plan.initiatives.filter((i) => p.late.get(i.id)! <= 0);
  out.push(`On time: ${fine.map((i) => i.name).join(", ") || "none"}.`);
  return out.join("\n").replace(/\u00a0/g, " ");
}
