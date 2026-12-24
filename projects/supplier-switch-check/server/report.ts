import type { Description, Value } from "./exchange.js";
import { IMPORTER_VERSION } from "./importers/index.js";
import type { Counts, Rules } from "./importers/types.js";
import type { RunOptions, Saved } from "./store.js";

export type Action = { kind: "rule"; rule: keyof Rules } | { kind: "keep" } | { kind: "nothing" };
export interface CauseLine { id: string; text: string; moved: number; answers: number; action: Action }
export interface Summary {
  people: number; same: number; numbers: number; answer: number; reason: number; fixed_by_rules: number;
  /** Changed in this run although the run before showed them as right. */
  hidden_before: number;
  causes: CauseLine[]; counts: { left: Counts; right: Counts }; verdict: string;
}

const isChange = (s: Saved) => s.result.changed === "answer" || s.result.changed === "reason";

export function summarize(saved: Saved[], options: RunOptions, causes: Description["causes"], before: Saved[] | null): Summary {
  const count = (kind: string) => saved.filter((s) => s.result.changed === kind).length;
  const wasRight = new Set(before?.filter((s) => !isChange(s)).map((s) => s.person));
  const counts = { left: zero(), right: zero() };
  for (const s of saved) for (const side of ["left", "right"] as const)
    for (const k of Object.keys(counts[side]) as (keyof Counts)[]) counts[side][k] += s.result[side].counts[k];
  const lines = Object.entries(causes).map(([id, c]): CauseLine => {
    const answers = saved.filter((s) => s.result.answer_causes.includes(id)).length;
    const rule = c.rule as keyof Rules | null;
    const action: Action = rule && !options.rules[rule] ? { kind: "rule", rule } : answers ? { kind: "keep" } : { kind: "nothing" };
    return { id, text: c.text, moved: saved.filter((s) => id in s.result.causes).length, answers, action };
  }).filter((l) => l.moved || l.answers).sort((a, b) => b.answers - a.answers || b.moved - a.moved);
  const s = {
    people: saved.length, same: count("same"), numbers: count("numbers"), answer: count("answer"), reason: count("reason"),
    fixed_by_rules: saved.filter((x) => isChange(x) && x.fixed_by_rules).length,
    hidden_before: before ? saved.filter((x) => isChange(x) && wasRight.has(x.person)).length : 0, causes: lines, counts,
  };
  return { ...s, verdict: verdict(s, options) };
}
const zero = (): Counts => ({ used: 0, joined: 0, dropped: 0, not_understood: 0 });

const people = (n: number) => (n === 1 ? "1 person" : `${n} people`);
const WORDS = ["no", "one", "two", "three"];

export function verdict(s: Omit<Summary, "verdict">, options: RunOptions): string {
  const changed = s.answer + s.reason;
  const parts = [
    ...(s.answer ? [`${s.answer} of ${people(s.people)} would get a different answer`] : []),
    ...(s.reason ? [s.answer ? `${s.reason} more would be refused for a different reason` : `${s.reason} of ${people(s.people)} would be refused for a different reason`] : []),
  ].join(" and ");
  if (options.kind === "definitions")
    return changed ? `${parts}.` : `No answer changes. None of the ${people(s.people)} would get a different answer or a different reason.`;
  if (!changed) return `Yes. None of the ${people(s.people)} would get a different answer or a different reason.`;
  const off = Object.values(options.rules).filter((on) => !on).length;
  const all = changed === 1 ? "This" : s.fixed_by_rules === changed ? "All of these" : `${s.fixed_by_rules} of these ${changed}`;
  if (off && s.fixed_by_rules)
    return `Not yet. ${parts}. ${all} ${all === "This" || s.fixed_by_rules === 1 ? "comes" : "come"} from ${WORDS[off]} ${off === 1 ? "rule" : "rules"} missing in the new importer, which you can switch on here.`;
  const hidden = s.hidden_before ? ` ${s.hidden_before} of them looked right in the run before only because one mistake hid another.` : "";
  return `Not for everyone. ${parts}.${hidden}`;
}

export type Choice = "everyone" | "nobody" | "matching";

const shown = (v: Value | undefined) => (v?.kind === "number" ? v.value : v ? `no number (${v.reason})` : "no number");
const ANSWER = { yes: "yes", no: "no", none: "no answer" };

/** The list a team can load: who moves, who stays, one reason each. */
export function decide(saved: Saved[], options: RunOptions, causes: Description["causes"], choice: Choice) {
  const line = (s: Saved) => {
    const r = s.result;
    if (!isChange(s)) return { person: s.person, reason: r.moved.length ? `same answer and same reason, ${r.moved.length} of ${Object.keys(r.left.values).length} numbers differ` : "same answer, same reason, same numbers" };
    const why = r.answer_causes.map((c) => causes[c]?.text ?? c).join("; ");
    const what = r.changed === "answer" ? `answer would go from ${ANSWER[r.left.answer]} to ${ANSWER[r.right.answer]}` : "would be refused for a different reason";
    return { person: s.person, reason: `${what}, average income ${shown(r.left.values.average_income)} to ${shown(r.right.values.average_income)}. ${why}` };
  };
  const moves = (s: Saved) => (choice === "everyone" ? true : choice === "nobody" ? false : !isChange(s));
  const [go, stay] = [saved.filter(moves).map(line), saved.filter((s) => !moves(s)).map(line)];
  const right = saved[0]?.result.right;
  return {
    decision: { everyone: "switch everyone", nobody: "do not switch", matching: "switch for those who match" }[choice],
    counts: { switch: go.length, stay: stay.length },
    importer: { version: IMPORTER_VERSION, rules: options.rules, rules_hash: right?.rules_hash ?? "" },
    definition: { version: right?.definition_version ?? "", hash: right?.definition_hash ?? "" },
    lender_rule: options.lender_rule, fetched_on: options.fetched_on, switch: go, stay_with_current_supplier: stay,
  };
}
