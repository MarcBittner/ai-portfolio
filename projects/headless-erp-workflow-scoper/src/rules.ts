import { ACTIONS, ARGS, Action, CHANNELS, Cond, Rejected, Rule, TRIGGERS, Trigger } from "./types";

const N = (s: string) => Number(s.replace(/,/g, ""));

export function parseLine(line: string, ask: string, source: Rule["source"]): Rule | Rejected {
  const parts = line.split("|").map((s) => s.trim());
  if (parts.length < 3) return { line, reason: "expected trigger | conditions | action | arg" };
  const [trigger, condText, action, arg = ""] = parts;
  if (!(TRIGGERS as readonly string[]).includes(trigger)) return { line, reason: `unknown trigger "${trigger}"` };
  if (!(ACTIONS as readonly string[]).includes(action)) return { line, reason: `unknown action "${action}"` };
  if (!ARGS[action as Action].includes(arg)) return { line, reason: `"${arg}" is not valid for ${action} (${ARGS[action as Action].join("/")})` };
  const conds: Cond[] = [];
  if (condText && condText !== "always") {
    for (const c of condText.split("&").map((s) => s.trim())) {
      const m = /^(channel|country|total|overdueDays)\s*(=|>|<)\s*(.+)$/.exec(c);
      if (!m) return { line, reason: `cannot read condition "${c}"` };
      const [, field, op, raw] = m;
      if (field === "channel" && !(CHANNELS as readonly string[]).includes(raw)) return { line, reason: `unknown channel "${raw}"` };
      if (field === "country" && !/^[A-Z]{2}$/.test(raw)) return { line, reason: `bad country "${raw}"` };
      if (field === "total" || field === "overdueDays") {
        if (!Number.isFinite(N(raw)) || op === "=") return { line, reason: `${field} needs > or < and a number` };
        const asked = new Set((ask.match(/\d[\d,]*/g) ?? []).map(N));
        if (!asked.has(N(raw)) && !asked.has(N(raw) / 1000)) return { line, reason: `number ${raw} does not appear in the ask` };
      }
      conds.push({ field: field as Cond["field"], op: op as Cond["op"], value: field === "total" || field === "overdueDays" ? N(raw) : raw });
    }
  }
  return { trigger: trigger as Trigger, conds, action: action as Action, arg, source, evidence: "" };
}

export const isRule = (x: Rule | Rejected): x is Rule => "trigger" in x;

export function condText(conds: Cond[]): string {
  return conds.length ? conds.map((c) => `${c.field}${c.op}${c.value}`).join(" & ") : "always";
}
export const ruleKey = (r: Rule) => `${r.trigger}|${condText(r.conds)}|${r.action}|${r.arg}`;
export const ruleLine = (r: Rule) => `${r.trigger} | ${condText(r.conds)} | ${r.action} | ${r.arg}`;
