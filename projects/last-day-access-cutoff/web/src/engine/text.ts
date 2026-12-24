import { closesAt } from "./model";
import { clock, fullDate, span } from "./time";
import type { Finishes, Plan, Run, Step, Way } from "./types";

const n = (v: number) => v.toLocaleString("en-US");
const plural = (k: number, one: string, many = `${one}s`) => `${n(k)} ${k === 1 ? one : many}`;

export const members = (w: Way) => (w.uncounted ? "members not counted yet" : plural(w.records, "member"));

/** Why this way closes when it does, or why it does not. */
export function why(w: Way, ways: Way[], f: Finishes, forced: string[], leaves: number): string {
  const at = closesAt(w, ways, f, forced);
  const own = f[w.id];
  if (w.kind === "device") {
    if (own === undefined) return "Nobody has sent the wipe. The files open without a connection.";
    if (w.onlineIn === null) return "The wipe is sent, but it only runs when the laptop is next online. Nobody knows when that is.";
    return w.onlineIn > own ? `The wipe runs when the laptop is online, at ${clock(leaves, w.onlineIn)}.` : "You send the wipe while it is online.";
  }
  if (own !== undefined && own <= at) return w.kind === "identity" ? "You block it and revoke its sessions." : "You close it by hand.";
  if (forced.includes(w.id)) return "The log shows it was used after it was called closed.";
  if (w.kind === "identity") return "Nobody has blocked it.";
  if (at < Infinity) {
    const parent = ways.find((p) => p.id === w.closesWith);
    if (parent) return `Ends when the account in ${parent.name} is removed.`;
    const byRemoval = w.removal === "removes" && w.removalMinutes <= (w.signIn === "sso" ? (w.sessionMinutes ?? Infinity) : Infinity);
    return byRemoval
      ? `Closes itself: the user is removed within ${span(w.removalMinutes)} of the sign-in block.`
      : `New sign-ins are blocked, but a session that is already open lasts up to ${span(w.sessionMinutes!)}.`;
  }
  if (w.kind === "app" && w.signIn === "password") return "It has its own password. Blocking the main account does not touch it.";
  if (w.kind === "app") return "A session that is already open has no time limit.";
  if (w.kind === "token") return "The key works without the person's account.";
  if (w.kind === "shared") return "The person knows the password. It works until it is changed.";
  return "The mail server keeps forwarding after the account is blocked.";
}

export function openLate(ways: Way[], f: Finishes, forced: string[], target: number): Way[] {
  return ways.filter((w) => w.records > 0 && closesAt(w, ways, f, forced) > target);
}

export function stepTitle(s: Step, w: Way): string {
  return s.type === "cut" ? w.step : w.handover!.what;
}

export function stepReason(s: Step, w: Way, plan: Plan, ways: Way[], target: number, leaves: number, forced: string[]): string {
  if (s.type === "prep") {
    return w.handover!.by === "leaver" ? "Only the person leaving can do this." : `Otherwise: ${w.handover!.ifMissed}`;
  }
  if (s.type === "handover") {
    const loss = plan.losses.find((l) => l.wayId === w.id);
    if (!loss) return "It can wait: the way closes later than this.";
    const cuts = plan.steps.filter((x) => x.type === "cut" && ways.find((y) => y.id === x.wayId)!.records > 0).map((x) => x.finish);
    const end = Math.max(0, ...cuts) + w.handover!.minutes;
    return `After the cut, because doing it first would move the last cut to ${clock(leaves, end)}, past ${clock(leaves, target)}.`;
  }
  const first = s.handoverFirst ? `First: ${w.handover!.what} (${span(w.handover!.minutes)}). There is time for it inside the limit. ` : "";
  if (w.kind === "identity") return `${first}Always first: it stops new sign-ins to everything behind single sign-on, also to apps missing from this list.`;
  if (w.records === 0) return `${first}Last: no member records here.`;
  const auto = closesAt(w, ways, Object.fromEntries(Object.entries(plan.finishes).filter(([k]) => k !== w.id)), forced);
  const tail = auto < Infinity ? ` By itself it would close at ${clock(leaves, auto)}.` : "";
  if (w.uncounted) return `${first}Members not counted yet.${tail}`;
  // A step on an app also ends the keys that close with it, so their members count towards its place in the order.
  const ended = ways.filter((x) => x.closesWith === w.id && !plan.steps.some((y) => y.type === "cut" && y.wayId === x.id));
  const total = w.records + ended.reduce((sum, x) => sum + x.records, 0);
  const minutes = s.finish - s.start;
  return `${first}${plural(total, "member")}${ended.length ? `, with ${ended.map((x) => x.name).join(", ")},` : ""} in ${span(minutes)}: ${n(Math.round(total / minutes))} a minute.${tail}`;
}

export function lossText(l: { text: string; from: number | null; to: number | null }, leaves: number): string {
  return l.from === null ? l.text : `${l.text} From ${clock(leaves, l.from)} to ${clock(leaves, l.to!)}.`;
}

/** ticked: every step is done, on the word of whoever pressed the button. proven: the log agrees for every way. */
export type Progress = "planned" | "ticked" | "proven";
export type Tone = "good" | "wait" | "bad";

export function headline(plan: Plan, target: number, leaves: number, progress: Progress = "planned"): { tone: Tone; title: string; detail: string } {
  const closes = clock(leaves, plan.lastClose);
  const handsOff = plan.unknown.length === 1 ? "One is out of your hands." : `${plan.unknown.length} are out of your hands.`;
  if (plan.overrun > 0) {
    const past = `${span(plan.overrun)} past your limit.`;
    return {
      tone: "bad", detail: `Your limit ${progress === "planned" ? "is" : "was"} ${clock(leaves, target)}.`,
      title: progress === "planned" ? `The last way into member records closes at ${closes}, ${past}`
        : `${progress === "ticked" ? "By your ticks, the" : "The log agrees: the"} last way into member records closed at ${closes}, ${past}`,
    };
  }
  const detail = `That is ${span(target - plan.lastClose)} inside your limit.`;
  if (plan.unknown.length) {
    return { tone: "bad", detail, title: progress === "planned" ? `Every way you can close will be closed by ${closes}. ${handsOff}`
      : `By your ticks, every way you can close was closed by ${closes}. ${handsOff}` };
  }
  if (progress === "ticked") return { tone: "wait", detail, title: `By your ticks, the last way into member records closed at ${closes}. The log has not confirmed it.` };
  if (progress === "proven") return { tone: "good", detail: `The last one closed at ${closes}. ${detail}`, title: "Every way into member records is closed, and the log agrees." };
  return { tone: "good", detail, title: `Every way into member records will be closed by ${closes}.` };
}

/** What would bring the end back inside the limit. Empty when nothing is left to decide. */
export function advice(plan: Plan, run: Run | null, ways: Way[], target: number, leaves: number): string {
  if (plan.overrun === 0 || !plan.steps.some((s) => s.type === "cut") || run?.forced.length) return "";
  const way = (id: string) => ways.find((w) => w.id === id)!;
  const names = (ids: string[]) => ids.map((id) => way(id).name).join(", ");
  if (plan.floors.length) {
    const fix = plan.floors.some((id) => way(id).kind === "device") ? "Take the device back in person" : "Shorten the session limit";
    return `${names(plan.floors)}: no step can close this in time. ${fix}, or accept a limit of ${span(plan.lastClose)}.`;
  }
  const [id, at] = Object.entries(run?.retryAt ?? {}).sort((a, b) => b[1] - a[1])[0] ?? [];
  if (id && at) return `${way(id.replace(/^h:/, "")).name} failed and has to wait until ${clock(leaves, at)}. If you can try it sooner, do.`;
  if (plan.helper) {
    return `Give ${plan.helper.length === 1 ? "this step" : "these steps"} to a second person at ${clock(leaves, run?.now ?? 0)}: ${names(plan.helper)}. Then you both finish by ${clock(leaves, target)}.`;
  }
  return "There is too much work left for one person inside the limit. The order below still protects most members first.";
}

/** What to tell the person who answers for security. Facts and open points, no verdict on whether it was a breach. */
export function message(ways: Way[], plan: Plan, run: Run | null, target: number, leaves: number, contradicted: string[] = [], proven = false): string {
  const name = (id: string) => ways.find((w) => w.id === id)!.name;
  const f = run ? run.done : {};
  const now = run?.now ?? 0;
  const open = ways.filter((w) => w.records > 0 && closesAt(w, ways, f, run?.forced) > now);
  const lines = [
    `Access of the person leaving on ${fullDate(leaves)}, at ${clock(leaves, 0)}.`,
    contradicted.length ? `The log disagrees with our steps. Still in use after the cut-off: ${contradicted.join(", ")}.`
      : run ? `Status at ${clock(leaves, now)}: ${open.length ? `${plural(open.length, "way")} into member records still open.` : proven ? "every way into member records is closed, and the log agrees." : "every step is ticked, but the log has not confirmed it yet."}`
      : "Status: planned, nothing done yet.",
  ];
  for (const w of open) {
    const at = closesAt(w, ways, plan.finishes, run?.forced);
    lines.push(`- ${w.name} (${members(w)}): ${at === Infinity ? "end not known" : `closes ${clock(leaves, at)}`}`);
  }
  if (plan.overrun > 0) lines.push(`We ${run && !plan.steps.length ? "missed" : "miss"} the limit of ${clock(leaves, target)} by ${span(plan.overrun)}.`);
  const failed = Object.keys(run?.retryAt ?? {});
  for (const id of failed) lines.push(`Failed: ${name(id.replace(/^h:/, ""))}. Next try ${clock(leaves, run!.retryAt[id])}.`);
  for (const id of run?.forced ?? []) lines.push(`The log shows ${name(id)} was used after it was called closed.`);
  for (const l of [...plan.losses, ...(run?.late ?? [])]) lines.push(`Not handed over in time: ${lossText(l, leaves)}`);
  if (!proven) lines.push(`To check: the access log from ${clock(leaves, 0)} to ${clock(leaves, plan.lastClose)}${plan.unknown.length ? " and later" : ""}, before anyone calls this closed.`);
  return lines.join("\n");
}
