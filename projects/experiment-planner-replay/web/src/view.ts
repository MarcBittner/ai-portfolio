import type { Card, Claim, Now, Opened, Plan, Score } from "./types";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const day = (d: string) => `${Number(d.slice(8))} ${MONTHS[Number(d.slice(5, 7)) - 1]} ${d.slice(0, 4)}`;
export const weeks = (n: number) => `${n} week${n === 1 ? "" : "s"}`;
export const mean = (v: number[]) => v.reduce((a, b) => a + b, 0) / v.length;
export const list = (v: string[]) => (v.length < 2 ? v.join("") : `${v.slice(0, -1).join(", ")} and ${v[v.length - 1]}`);

/** "Sputter power, W" → name and unit. */
export function parts(name: string): [string, string] {
  const at = name.lastIndexOf(", ");
  return at < 0 ? [name, ""] : [name.slice(0, at), name.slice(at + 2)];
}
export function rangeText(names: Record<string, string>, c: Pick<Claim, "factor" | "low" | "high">): string {
  const [name, unit] = parts(names[c.factor] ?? c.factor);
  return `${name} ${c.low === c.high ? c.low : `${c.low} to ${c.high}`}${unit ? (unit === "%" ? "%" : ` ${unit}`) : ""}`;
}

export const planLabel = (week: number) => `Plan week ${week}`;
export const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** Who made the plans of one replay: "rules", "model:<name>", and "you" once the visitor changed something. */
export function madeBy(before: string[], plan: Plan): string[] {
  const { who } = plan;
  const now = [who.proposer === "model" ? `model:${who.model || "the model"}` : "rules", who.trouble ? "rules" : "",
    plan.claims.some((c) => c.by === "you" && c.verdict === "keep") ? "you" : ""];
  return [...new Set([...before, ...now.filter(Boolean)])];
}
export function player(by: string[], fair: boolean): string {
  if (!fair) return "Agents that saw the final report";
  const model = by.find((b) => b.startsWith("model:"))?.slice(6);
  return `Agents, ${!model ? "by rule" : by.includes("rules") ? `partly with ${model}` : `with ${model}`}${by.includes("you") ? ", with your changes" : ""}`;
}

/** The second limit. The samples measure how many percent are left after heat, an own file may measure anything. */
export const limitText = (c: Card) => (c.kept === null ? "" : c.id === "own" ? `, and kept of at least ${c.kept}` : `, and at least ${c.kept}% of it left after heat`);

/** The sentence over the chart: what has just happened, and what it means. */
export function headline(o: Opened, now: Now, plan: Plan | null, clean: boolean): string {
  const unit = o.card.result_name === "efficiency" ? "%" : "";
  const goal = `${o.card.target}${unit}`;
  if (o.team.reached === null) return `No run of this campaign reached ${goal}. Lower the target to replay it.`;
  if (now.reached === 1) return `The team’s first week already reached ${goal}, so no planner has anything to do. Raise the target to replay it.`;
  if (now.reached !== null) {
    if (!clean) return `Week ${now.reached}, but this does not count. The agents had read the answer.`;
    const chance = o.chance ?? 0;
    return `The agents reached ${goal} in week ${now.reached}. Random order needs ${chance} weeks on average. One replay can be luck, so score all campaigns below.`;
  }
  if (now.left === 0) return "All runs are used up, and none reached the target.";
  if (plan) {
    const kept = plan.claims.filter((c) => c.verdict === "keep"), steer = kept.length, out = plan.claims.filter((c) => c.verdict === "drop").length;
    const refuted = plan.claims.filter((c) => c.code === "AGAINST_OUR_DATA").length;
    const why = refuted ? `Our own runs speak against ${refuted === 1 ? "a claim, so it is" : `${refuted} claims, so they are`} dropped. ` : out ? `${out === 1 ? "A claim is" : `${out} claims are`} dropped. ` : "";
    return `${why}${steer ? `${steer === 1 ? "One claim steers" : `${steer} claims steer`} the ${plan.picks.length} runs of week ${plan.week}: ${list(kept.map((c) => rangeText(o.card.names, c)))}.` : `The optimizer picks week ${plan.week} alone.`}`;
  }
  const n = now.line.length;
  if (n === 1) return `The team needed ${weeks(o.team.reached)} to reach ${goal}. Would the agents have picked the runs better?`;
  const [before, best] = [now.line[n - 2], now.line[n - 1]];
  if (best === null) return `Week ${n} gave no run within the limits yet.`;
  return best === before ? `Week ${n} brought nothing better than ${best}${unit}.` : `Week ${n} raised the best result ${before === null ? "" : `from ${before}${unit} `}to ${best}${unit}. The target is ${goal}.`;
}

/** Same first weeks for both planners, so the difference is taken start by start. Clear means more than two standard errors. */
export function compare(s: Score): { gain: number; clear: boolean } {
  const d = s.weeks.optimizer.map((v, i) => v - s.weeks.agents[i]);
  const gain = mean(d);
  const error = Math.sqrt(d.reduce((a, v) => a + (v - gain) ** 2, 0) / (d.length - 1) / d.length);
  return { gain, clear: gain !== 0 && Math.abs(gain) > 2 * error };
}

export function verdict(scores: Score[]): string {
  const ahead = scores.filter((s) => compare(s).clear && compare(s).gain > 0).map((s) => s.title);
  const behind = scores.filter((s) => compare(s).clear && compare(s).gain < 0).map((s) => s.title);
  const first = ahead.length && behind.length ? "Neither planner wins everywhere."
    : ahead.length ? "The agents are ahead." : behind.length ? "The optimizer alone is ahead." : "No clear difference between the two planners.";
  const more = [ahead.length ? `The agents save weeks in ${list(ahead)}.` : "", behind.length ? `They cost weeks in ${list(behind)}.` : ""].filter(Boolean).join(" ");
  return more ? `${first} ${more}` : first;
}

/** Tick values for a scale: about n round numbers between low and high. */
export function ticks(low: number, high: number, n = 5): number[] {
  const raw = (high - low) / n;
  if (!(raw > 0)) return [low];
  const base = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((k) => k * base).find((s) => s >= raw)!;
  const out = [];
  for (let v = Math.ceil(low / step) * step; v <= high + step * 1e-6; v += step) out.push(Number(v.toPrecision(10)));
  return out;
}
