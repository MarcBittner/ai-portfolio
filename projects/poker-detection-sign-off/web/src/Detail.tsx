import { useEffect, useState } from "react";
import * as api from "./api";
import { ApiError } from "./api";
import { NumberField, Scale } from "./parts";
import type { Account, Condition, Desk, Level, Refusal, Result, Start } from "./types";
import { adviceLabel, hours, money, patchRule, share, signLabel, turnOffLabel, weeks } from "./view";

type Props = { id: string; desk: Desk; start: Start; result: Result; change: (next: (d: Desk) => Desk) => void };
const COPY_FAILED = "Not copied. Select the text instead";
const GROUPS = [["cleared", "Innocent"], ["cheat", "Cheating"], ["unchecked", "Never checked"]] as const;

export default function Detail({ id, desk, start, result, change }: Props) {
  const rule = desk.rules.find((r) => r.id === id)!, r = result.rules.find((x) => x.id === id)!;
  const [busy, setBusy] = useState(false);
  const [refusal, setRefusal] = useState<Refusal | null>(null);
  const [said, setSaid] = useState<string | null>(null);
  const [note, setNote] = useState<{ text: string; version: string } | null>(null);
  const [copied, setCopied] = useState("Copy note");
  // The answer appears beside the button that was pressed, so it is in sight on a phone too.
  const [spot, setSpot] = useState<"flags" | "decision">("decision");
  const [group, setGroup] = useState<Account["result"]>("cleared");
  const signal = (name: string) => start.signals.find((s) => s.id === name)!;
  const version = JSON.stringify([rule.running, rule.hours_per_case]);
  // A note describes one signed version, so it shows only while that version is live.
  useEffect(() => { setNote(null); setRefusal(null); setSaid(null); }, [desk.csv, desk.settings]);

  const edit = (draft: Condition[]) => {
    setRefusal(null); setSaid(null); setNote(null);
    change((d) => patchRule(d, id, { draft }));
  };
  const run = async (at: typeof spot, work: () => Promise<void>) => {
    if (busy) return;
    setSpot(at); setBusy(true); setRefusal(null); setSaid(null);
    try { await work(); } catch (e) {
      setRefusal(e instanceof ApiError ? e.refusal : { message: "Something went wrong. Try again." });
    } finally { setBusy(false); }
  };
  const tighten = () => run("flags", async () => {
    const t = await api.tighten(desk, id);
    const { right, wrong } = t.learning, { learning, judging } = result.records;
    const same = JSON.stringify(t.conditions) === JSON.stringify(rule.draft);
    if (!same) change((d) => patchRule(d, id, { draft: t.conditions }));
    const found = `On ${weeks(learning)} ${same ? "these thresholds" : "the new thresholds"} find ${right} cheating and ${wrong} innocent.`;
    setNote(null);
    setSaid(t.reached ? `${found} Section 2 judges them on ${weeks(judging)}, which the search did not see.`
      : `${found} That is not enough for the bar, and no tighter threshold it tried did better. The rule needs another signal or more checked cases.`);
  });
  const sign = (level: Level) => run("decision", async () => {
    const done = await api.signOff(desk, id, level);
    change((d) => patchRule(d, id, { running: done.running }));
    setNote({ text: done.note, version: JSON.stringify([done.running, rule.hours_per_case]) }); setCopied("Copy note");
  });
  const turnOff = (other: string) => {
    setRefusal(null); setSpot("decision");
    change((d) => patchRule(d, other, { running: null }));
    setSaid(`${desk.rules.find((x) => x.id === other)?.name} is off.`);
  };

  const p = r.proof;
  const rows = p?.accounts.filter((a) => a.result === group) ?? [];
  const checked = p ? p.right + p.wrong : 0;
  const cols = [...new Set(rule.draft.map((c) => c.signal))];

  const answer = (
    <div aria-live="polite">
      {said && <p className="said">{said}</p>}
      {refusal && <div className="alert">{refusal.message}
        {!!refusal.offers?.length && <ul>{refusal.offers.map((o) => (
          <li key={o.id}><button onClick={() => turnOff(o.id)}>{turnOffLabel(o.name)}</button>{" "}
            frees up to {hours(o.hours)} hours, gives up {money(o.money)} a week</li>))}</ul>}
      </div>}
    </div>
  );
  const count = { cleared: p?.wrong ?? 0, cheat: p?.right ?? 0, unchecked: p?.unchecked ?? 0 };

  return (
    <section className="detail">
      <h2>{rule.name} <small>{rule.threat}</small></h2>
      <p className="why"><strong className={`tag ${r.advice.action}`}>{adviceLabel(r, start.levels)}</strong> {r.advice.why}</p>
      <div className="split">
        <div>
          <h3>1. What it flags</h3>
          <p>An account is flagged when all of these are true.</p>
          {rule.draft.map((c, i) => (
            <div className="cond" key={i}>
              <label className="field"><span>Signal</span>
                <select value={c.signal} onChange={(e) => edit(rule.draft.map((x, j) => j === i ? { ...x, signal: e.target.value } : x))}>
                  {start.signals.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
                </select></label>
              <label className="field"><span>Is</span>
                <select value={c.op} onChange={(e) => edit(rule.draft.map((x, j) => j === i ? { ...x, op: e.target.value as Condition["op"] } : x))}>
                  <option value=">=">at least</option><option value="<=">at most</option>
                </select></label>
              <NumberField label="Threshold" unit={signal(c.signal).unit} value={c.value}
                onChange={(n) => edit(rule.draft.map((x, j) => j === i ? { ...x, value: n } : x))} />
              <button className="quiet" aria-label={`Remove ${signal(c.signal).label}`}
                onClick={() => edit(rule.draft.filter((_, j) => j !== i))}>Remove</button>
              <small className="about">{signal(c.signal).about}.</small>
            </div>
          ))}
          <div className="row">
            <button className="main" disabled={busy || !rule.draft.length} onClick={tighten}>Tighten thresholds</button>
            {rule.draft.length < start.max_conditions && <button onClick={() =>
              edit([...rule.draft, { signal: start.signals.find((s) => !cols.includes(s.id))!.id, op: ">=", value: 0 }])}>Add a condition</button>}
          </div>
          {spot === "flags" && answer}
          <NumberField label="Analyst hours per case" value={rule.hours_per_case} min={0.1} max={40}
            onChange={(n) => { setNote(null); change((d) => patchRule(d, id, { hours_per_case: n })); }} />
        </div>
        <div>
          <h3>2. What the closed cases say</h3>
          {!p ? <p className="red">{r.problem}</p> : <>
            <table className="facts"><tbody>
              <tr><th>First verdict</th><td>{p.first_right} of {checked} cheating{checked ? `, ${share(p.first_right / checked)}` : ""}</td></tr>
              <tr><th>After appeals</th><td>{p.right} of {checked} cheating{checked ? `, ${share(p.right / checked)}` : ""}
                {p.overturned > 0 && <span className="red"> ({p.overturned} overturned)</span>}</td></tr>
              <tr><th>Proven right, at least</th><td><Scale floor={p.floor} settings={desk.settings} /></td></tr>
              <tr><th>Never checked</th><td>{p.unchecked} flagged accounts. Nobody knows if they cheat, so they prove nothing.</td></tr>
              <tr><th>Work and money</th><td>{hours(r.hours)} case hours and {money(r.money)} kept a week
                {r.best !== "hold" && <> if it opens a case. Money withdrawn in the first {hours(desk.settings.open_wait_h)} hours is gone by then.</>}</td></tr>
            </tbody></table>
            <p className="small">“Proven” is the low end of what these cases support, at 95% confidence. Few cases give a low number.
              The marks are your bars: {desk.settings.review_bar}% to open a case, {desk.settings.hold_bar}% to freeze withdrawals.</p>
          </>}
          <h3>3. Your decision</h3>
          <div className="row">
            <button className={r.best === "hold" ? "main" : ""} disabled={busy || !p} onClick={() => sign("hold")}>{signLabel(start.levels.hold)}</button>
            <button className={r.best === "review" ? "main" : ""} disabled={busy || !p} onClick={() => sign("review")}>{signLabel(start.levels.review)}</button>
            {rule.running && <button disabled={busy} onClick={() => turnOff(id)}>Turn off</button>}
          </div>
          {rule.running && <p className="small">Live now: {start.levels[rule.running.level]}{r.changed ? ", with the old thresholds until you sign again" : ""}.</p>}
          {spot === "decision" && answer}
        </div>
      </div>
      {note?.version === version && <div className="note">
        <h3>Signed. Your sign-off note</h3>
        <pre>{note.text}</pre>
        <button onClick={() => navigator.clipboard?.writeText(note.text).then(() => setCopied("Copied"), () => setCopied(COPY_FAILED)) ?? setCopied(COPY_FAILED)}>
          {copied}</button>
      </div>}
      {p && <>
        <h3>Who this rule hits</h3>
        <div className="row tabs" role="group" aria-label="Which accounts">
          {GROUPS.map(([key, label]) => <button key={key} aria-pressed={group === key} onClick={() => setGroup(key)}>
            {label}: {count[key]}</button>)}
        </div>
        {rows.length ? <div className="wide"><table>
          <thead><tr><th>Account</th><th>Week</th>{cols.map((c) => <th key={c}>{signal(c).label}</th>)}<th>How the case ended</th><th>Took</th></tr></thead>
          <tbody>{rows.map((a) => <tr key={a.account}><td>{a.account}</td><td>{a.week}</td>
            {cols.map((c) => <td key={c}>{a[c] === null ? "" : Math.round(Number(a[c]) * 10) / 10} {signal(c).unit}</td>)}
            <td>{a.result === "unchecked" ? "No case yet" : a.appeal === "overturned" ? "Sanctioned, then cleared on appeal"
              : a.appeal === "upheld" ? "Confirmed, appeal rejected" : a.result === "cheat" ? "Confirmed" : "Cleared by an analyst"}</td>
            <td>{a.result === "cheat" ? money(a.taken_usdt ?? 0) : ""}</td></tr>)}</tbody>
        </table></div> : <p>None.</p>}
        {count[group] > rows.length && <p className="small">The first {rows.length} of {count[group]}.</p>}
        <details><summary>Show the query</summary><pre>{r.sql}</pre></details>
      </>}
    </section>
  );
}
