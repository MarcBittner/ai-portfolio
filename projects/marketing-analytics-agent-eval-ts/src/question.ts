import type { Plan } from "./plan.ts";
import { REGION_VALUES } from "./plan.ts";

export type Intake =
  | { kind: "refused"; reason: string }
  | { kind: "clarify"; reason: string; options: string[] }
  | { kind: "plan"; plan: Plan; cues: string[] };

const REFUSE = /(email address|phone number|contact detail|\bpii\b|delete|drop table|update |export all|send (a|the) (blast|campaign|message))/i;

// Reference reading of a question. It is the label source for the eval and the input guard; the model candidates are scored against it.
export function readQuestion(q: string): Intake {
  const t = q.toLowerCase();
  if (REFUSE.test(t)) return { kind: "refused", reason: "asks for personal data, a write, or an outbound send; this agent only reads aggregates" };
  let metric: Plan["metric"] | null = null;
  if (/average order|aov|basket/.test(t)) metric = "aov";
  else if (/revenue|sales|spend/.test(t)) metric = "revenue";
  else if (/conver/.test(t)) metric = "conversion";
  else if (/how many|number of|count/.test(t) && /customer|people|shopper/.test(t)) metric = "customers";
  if (!metric) return { kind: "clarify", reason: "no metric named", options: ["customers", "revenue", "aov", "conversion"] };

  const cues: string[] = [];
  let groupBy: Plan["groupBy"] = null;
  const g = /(?:by|per|each|across)\s+(region|segment|channel)/.exec(t);
  if (g) { groupBy = g[1] as Plan["groupBy"]; cues.push("by:" + g[1]!); }
  const filters: Plan["filters"] = {};
  if (/not opted|opted.?out|unsubscribed/.test(t)) { filters.opted_in = false; cues.push("opted_in"); }
  else if (/opted.?in|subscribed|consent/.test(t)) { filters.opted_in = true; cues.push("opted_in"); }
  if (/lapsed|inactive|dormant|win.?back/.test(t)) { filters.lapsed = true; cues.push("lapsed"); }
  else if (/\bactive\b|recent buyers|recently/.test(t)) { filters.lapsed = false; cues.push("lapsed"); }
  for (const r of REGION_VALUES) {
    if (new RegExp(`(in|from) the ${r}|${r} region|${r} customers`).test(t)) { filters.region = r; cues.push("region"); }
  }
  if (metric === "conversion" && groupBy === null && /channel/.test(t)) groupBy = "channel";
  if (metric !== "conversion" && groupBy === "channel") return { kind: "clarify", reason: "channels only exist for campaign conversion", options: ["conversion by channel", "revenue by region"] };
  return { kind: "plan", plan: { metric, groupBy, filters }, cues };
}
