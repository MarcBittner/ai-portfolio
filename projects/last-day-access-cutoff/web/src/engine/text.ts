import { closesAt } from "./model";
import { clock, fullDate, span } from "./time";
import type { Finishes, Plan, Run, Step, Way } from "./types";

const n = (v: number) => v.toLocaleString("en-US");
const plural = (k: number, one: string, many = `${one}s`) => `${n(k)} ${k === 1 ? one : many}`;

/** Why this way closes when it does, or why it does not. */
export function why(w: Way, ways: Way[], f: Finishes, forced: string[], leaves: number): string {
  const at = closesAt(w, ways, f, forced);
  const own = f[w.id];
  if (w.kind === "device") {
    if (own === undefined) return "Nobody has sent the wipe. The files open without a connection.";
    if (w.onlineIn === null) return "The wipe is sent, but it only runs when the laptop is next online. Nobody knows when that is.";
    return w.onlineIn > own ? `The wipe waits until the laptop is online at ${clock(leaves, w.onlineIn)}.` : "You send the wipe while it is online.";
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
  if (w.kind === "identity") return `${first}Always first: it also stops new sign-ins to apps nobody put on the list.`;
  if (w.records === 0) return `${first}Last: no member records here.`;
  const auto = closesAt(w, ways, Object.fromEntries(Object.entries(plan.finishes).filter(([k]) => k !== w.id)), forced);
  const tail = auto < Infinity ? ` By itself it would close at ${clock(leaves, auto)}.` : "";
  return `${first}${plural(w.records, "member")} for ${span(s.finish - s.start)} of work.${tail}`;
}

export function lossText(l: { text: string; from: number | null; to: number | null }, leaves: number): string {
  return l.from === null ? l.text : `${l.text} From ${clock(leaves, l.from)} to ${clock(leaves, l.to!)}.`;
}

export function headline(plan: Plan, target: number, leaves: number, finished = false): { good: boolean; title: string; detail: string } {
  const good = plan.overrun === 0 && plan.unknown.length === 0;
  const closes = clock(leaves, plan.lastClose);
  const title = plan.overrun > 0
    ? `The last way into member records closes at ${closes}, ${span(plan.overrun)} past your limit.`
    : plan.unknown.length
      ? `Every way you can close ${finished ? "is closed since" : "will be closed by"} ${closes}. ${plan.unknown.length === 1 ? "One is" : `${plan.unknown.length} are`} out of your hands.`
      : `Every way into member records ${finished ? "is closed since" : "will be closed by"} ${closes}.`;
  const detail = plan.overrun > 0
    ? `Your limit is ${clock(leaves, target)}.`
    : `That is ${span(target - plan.lastClose)} inside your limit.`;
  return { good, title, detail };
}

/** What to tell the person who answers for security. Facts and open points, no verdict on whether it was a breach. */
export function message(ways: Way[], plan: Plan, run: Run | null, target: number, leaves: number, contradicted: string[] = []): string {
  const name = (id: string) => ways.find((w) => w.id === id)!.name;
  const f = run ? run.done : {};
  const now = run?.now ?? 0;
  const open = ways.filter((w) => w.records > 0 && closesAt(w, ways, f, run?.forced) > now);
  const lines = [
    `Access of the person leaving on ${fullDate(leaves)}, at ${clock(leaves, 0)}.`,
    contradicted.length ? `The log disagrees with our steps. Still in use after the cut-off: ${contradicted.join(", ")}.`
      : run ? `Status at ${clock(leaves, now)}: ${open.length ? `${plural(open.length, "way")} into member records still open.` : "every way into member records is closed."}`
      : "Status: planned, nothing done yet.",
  ];
  for (const w of open) {
    const at = closesAt(w, ways, plan.finishes, run?.forced);
    lines.push(`- ${w.name} (${plural(w.records, "member")}): ${at === Infinity ? "end not known" : `closes ${clock(leaves, at)}`}`);
  }
  if (plan.overrun > 0) lines.push(`We miss the limit of ${clock(leaves, target)} by ${span(plan.overrun)}.`);
  const failed = Object.keys(run?.retryAt ?? {});
  for (const id of failed) lines.push(`Failed: ${name(id.replace(/^h:/, ""))}. Next try ${clock(leaves, run!.retryAt[id])}.`);
  for (const id of run?.forced ?? []) lines.push(`The log shows ${name(id)} was used after it was called closed.`);
  for (const l of [...plan.losses, ...(run?.late ?? [])]) lines.push(`Not handed over in time: ${lossText(l, leaves)}`);
  lines.push(`To check: the access log from ${clock(leaves, 0)} to ${clock(leaves, plan.lastClose)}${plan.unknown.length ? " and later" : ""}, before anyone calls this closed.`);
  return lines.join("\n");
}
