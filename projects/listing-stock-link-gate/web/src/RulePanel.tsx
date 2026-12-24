import { useMemo, useState } from "react";
import { CHECKS, type CheckName, type Listing } from "./checks";
import { advise, AUDIT_DAY_7, measure, worth, wrongLinks, type Advice, type Measured, type Rule, type Team } from "./rule";
import { makeAudit, SKUS } from "./sample";
import { pct, says, spec } from "./spec";

const AUDIT = makeAudit();
const TONE = { off: "stop", useless: "stop", unproven: "hold", overload: "hold", on: "go" };

type Worth = Record<string, { stops: number; sends: number }>;

function words(m: Measured, a: Advice, t: Team, rule: Rule, each: Worth): { title: string; reason: string; next: string } {
  const load = `It leaves ${Math.round(a.reviews)} of ${t.perDay} listings a day to people. That is ${a.hours.toFixed(1)} hours, and you have ${t.hours}.`;
  const sure = `${m.wrong} of the ${m.alone} links it makes itself are wrong (${pct(a.rate)})`;
  /* Best means most wrong links stopped for each listing it sends to a person. */
  const gain = (c: { name: string }) => each[c.name].stops / Math.max(1, each[c.name].sends);
  const best = CHECKS.filter((c) => !rule.on.includes(c.name)).sort((x, y) => gain(y) - gain(x))[0];
  const idle = CHECKS.filter((c) => rule.on.includes(c.name) && !each[c.name].stops && each[c.name].sends).sort((x, y) => each[y.name].sends - each[x.name].sends)[0];
  const add = best && each[best.name].stops ? `Add ${best.label}. It stops ${each[best.name].stops} more wrong links for ${each[best.name].sends} more reviews.` : "";
  switch (a.code) {
    case "useless": return { title: "This rule links nothing", reason: load, next: "Take a check out, or let missing data pass." };
    case "off": return { title: "Keep this rule switched off", reason: `${sure}. Your limit is ${t.limit}%.`, next: add || "No other check here stops them. Leave these listings to people." };
    case "unproven": return { title: "Not proven yet", reason: `${sure}. That is within ${t.limit}%, but from a sample this size the true rate can be as high as ${pct(a.upper)}.`,
      next: `${add} ${add ? "Or open" : "Open"} ${a.more} more links by hand and find no mistake.`.trim() };
    case "overload": return { title: "Safe, but too much work for people", reason: `${sure}. ${load}`, next: idle ? `Take out ${idle.label}. It stops no wrong link that the others miss.` : "Plan more review hours, or accept fewer listings a day." };
    case "on": return { title: "Switch this rule on", reason: `${sure}. The true rate is at most ${pct(a.upper)}, 95% sure. ${load}`,
      next: `On day 7, open ${AUDIT_DAY_7} links it made. Switch it off at ${a.kill} or more wrong.` };
  }
}

function NumberField({ label, value, min, max, onChange }: { label: string; value: number; min: number; max: number; onChange: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  const n = Number(text), ok = text.trim() !== "" && Number.isFinite(n) && n >= min && n <= max;
  return <label className="num">{label}
    <input inputMode="decimal" value={text} aria-invalid={!ok} onChange={(e) => {
      setText(e.target.value);
      const v = Number(e.target.value);
      if (e.target.value.trim() && Number.isFinite(v) && v >= min && v <= max) onChange(v);
    }} />
    {!ok && <span className="error">{min} to {max}</span>}
  </label>;
}

type Props = { rule: Rule; team: Team; cases: Listing[]; onRule: (r: Rule) => void; onTeam: (t: Team) => void };

export function RulePanel({ rule, team, cases, onRule, onTeam }: Props) {
  const m = useMemo(() => measure(AUDIT, SKUS, rule), [rule]);
  const each = useMemo(() => Object.fromEntries(CHECKS.map((c) => [c.name, worth(AUDIT, SKUS, rule, c.name)])), [rule]);
  const wrong = useMemo(() => wrongLinks(AUDIT, SKUS, rule).slice(0, 3), [rule]);
  const a = useMemo(() => advise(m, team), [m, team]), text = words(m, a, team, rule, each);
  const [note, setNote] = useState<string | null>(null), [copied, setCopied] = useState(false);

  const toggle = (name: CheckName) => onRule({ ...rule, on: CHECKS.map((c) => c.name).filter((c) => (c === name ? !rule.on.includes(c) : rule.on.includes(c))) });
  const copy = async () => {
    const out = spec(rule, team, m, a, cases, SKUS);
    try {
      await navigator.clipboard.writeText(out);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch { setNote(out); }
  };

  return <section className="panel rule" aria-labelledby="h-rule">
    <div>
      <h2 id="h-rule">The rule</h2>
      <p>Link a listing without a person when its barcode is in the catalog and these agree:</p>
      <ul className="checks">
        {CHECKS.map((c) => {
          const on = rule.on.includes(c.name), w = each[c.name];
          return <li key={c.name}><label>
            <input type="checkbox" checked={on} onChange={() => toggle(c.name)} />
            <span><b>{c.label}</b><small>{on ? "Stops" : "Would stop"} {w.stops} more wrong {w.stops === 1 ? "link" : "links"} and {on ? "sends" : "send"} {w.sends} more listings to people</small></span>
          </label></li>;
        })}
      </ul>
      <div className="fields">
        <label>If data is missing <select value={rule.missing} onChange={(e) => onRule({ ...rule, missing: e.target.value as Rule["missing"] })}>
          <option value="person">ask a person</option><option value="pass">let it pass</option>
        </select></label>
        <label>Wrong links allowed <select value={team.limit} onChange={(e) => onTeam({ ...team, limit: Number(e.target.value) })}>
          {[0.5, 1, 2, 5].map((x) => <option key={x} value={x}>{x}%</option>)}
        </select></label>
        <NumberField label="New listings a day" value={team.perDay} min={1} max={100000} onChange={(perDay) => onTeam({ ...team, perDay })} />
        <NumberField label="Minutes per review" value={team.minutes} min={0.5} max={60} onChange={(minutes) => onTeam({ ...team, minutes })} />
        <NumberField label="Review hours a day" value={team.hours} min={0} max={1000} onChange={(hours) => onTeam({ ...team, hours })} />
      </div>
    </div>
    <div aria-live="polite">
      <div className={`verdict ${TONE[a.code]}`}>
        <h3>{text.title}</h3><p>{text.reason}</p><p>Next: {text.next}</p>
      </div>
      <dl className="figures">
        <div><dt>Linked by the rule</dt><dd>{m.alone}<small> of {m.total}</small></dd></div>
        <div><dt>Wrong links</dt><dd className={m.wrong ? "bad" : ""}>{m.wrong}</dd></div>
        <div><dt>Units off in 14 days</dt><dd className={m.units ? "bad" : ""}>{m.units.toLocaleString("en-US")}</dd></div>
      </dl>
      {wrong.length > 0 && <>
        <h4>The most costly links it gets wrong</h4>
        <ul className="wrong">{wrong.map((w) => <li key={w.listing.id}>
          <b>{w.listing.title}</b><span>Links {says(w.recipe, SKUS)}. The parcel holds {says(w.listing.truth!, SKUS)}. {w.units} units off.</span>
        </li>)}</ul>
      </>}
      <p className="muted">Measured on {m.total} invented listings whose parcels were opened and counted.</p>
      <button className="quiet" onClick={copy}>{copied ? "Copied" : "Copy build spec"}</button>
      {note && <label className="note">Copying is blocked in this browser. Select the spec here:<textarea readOnly rows={8} value={note} onFocus={(e) => e.target.select()} /></label>}
    </div>
  </section>;
}
