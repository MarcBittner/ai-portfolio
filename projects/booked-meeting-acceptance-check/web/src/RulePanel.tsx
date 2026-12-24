import { useEffect, useRef, useState } from "react";
import type { Rule } from "./api";

type Num = "min_employees" | "max_employees" | "max_start_months" | "contract_lead_months" | "target";
const NUMBERS: [Num, string, number, number][] = [
  ["min_employees", "Fewest employees", 1, 1000000], ["max_employees", "Most employees", 1, 1000000],
  ["max_start_months", "Start within (months)", 1, 36], ["contract_lead_months", "Talk before a contract ends (months)", 0, 24],
  ["target", "Accepted meetings to reach this week", 1, 100],
];
const NEEDS: ["need_pain" | "need_decider" | "need_timing" | "need_time", string][] = [
  ["need_pain", "A problem in the buyer's words"], ["need_decider", "The person who decides is coming"],
  ["need_timing", "A date they need it by"], ["need_time", "A yes to the day and time"],
];

export function RulePanel({ rule, onChange, onClose }: { rule: Rule; onChange: (r: Rule) => Promise<boolean>; onClose: () => void }) {
  const [draft, setDraft] = useState(() => ({
    ...Object.fromEntries(NUMBERS.map(([k]) => [k, String(rule[k])])) as Record<Num, string>,
    industries: rule.industries.join(", "), regions: rule.regions.join(", "),
    need_pain: rule.need_pain, need_decider: rule.need_decider, need_timing: rule.need_timing, need_time: rule.need_time,
  }));
  const first = useRef(true);
  const send = useRef(onChange);
  send.current = onChange;

  const list = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean).slice(0, 20);
  const bad = NUMBERS.find(([k, , lo, hi]) => !/^\d+$/.test(draft[k].trim()) || +draft[k] < lo || +draft[k] > hi);
  const problem = bad ? `"${bad[1]}" must be a whole number from ${bad[2]} to ${bad[3]}.`
    : +draft.min_employees > +draft.max_employees ? "Fewest employees is larger than most employees."
      : !list(draft.industries).length || !list(draft.regions).length ? "Name at least one industry and one region." : "";

  useEffect(() => {
    if (first.current) { first.current = false; return; }
    if (problem) return;
    const t = setTimeout(() => void send.current({
      ...draft, ...Object.fromEntries(NUMBERS.map(([k]) => [k, +draft[k]])) as Record<Num, number>,
      industries: list(draft.industries), regions: list(draft.regions),
    }), 300);
    return () => clearTimeout(t);
  }, [draft, problem]);

  return (
    <section className="panel">
      <div className="bar"><h3>What your AEs accept</h3><button onClick={onClose}>Close</button></div>
      <p>Change a value and every meeting is checked again.</p>
      <div className="fields">
        <label>Industries, with commas<input value={draft.industries} maxLength={400} onChange={(e) => setDraft({ ...draft, industries: e.target.value })} /></label>
        <label>Regions, with commas<input value={draft.regions} maxLength={400} onChange={(e) => setDraft({ ...draft, regions: e.target.value })} /></label>
        {NUMBERS.map(([k, label]) => (
          <label key={k}>{label}<input inputMode="numeric" maxLength={7} value={draft[k]} onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} /></label>
        ))}
      </div>
      <fieldset><legend>A meeting needs</legend>
        {NEEDS.map(([k, label]) => (
          <label key={k} className="tick"><input type="checkbox" checked={draft[k]} onChange={(e) => setDraft({ ...draft, [k]: e.target.checked })} />{label}</label>
        ))}
      </fieldset>
      {problem && <p className="error" role="alert">{problem} The last valid rule is still used.</p>}
    </section>
  );
}
