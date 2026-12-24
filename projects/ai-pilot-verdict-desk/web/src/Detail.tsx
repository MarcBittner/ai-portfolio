import { useEffect, useState } from "react";
import { call, Refused } from "./api";
import type { Book, Checked, Pilot, Result, Slot } from "./types";
import { mins, money, peel, rate, READING, scale, sheetCsv, whole } from "./view";

const CLAIM: Record<string, string> = {
  holds: "✓ Holds", too_high: "✕ Too high", cautious: "✓ Lower than the log", not_shown: "? Not shown", contradicted: "✕ Log says otherwise",
};

export function NumberField({ label, value, onChange, min, max, step }: {
  label: string; value: number; onChange: (n: number) => void; min: number; max: number; step?: number;
}) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text);
  const bad = text.trim() === "" || !Number.isFinite(n) || n < min || n > max || (!step && !Number.isInteger(n));
  const commit = () => { if (!bad && n !== value) onChange(n); };
  return (
    <label>{label}
      <input inputMode="decimal" value={text} aria-invalid={bad} onChange={(e) => setText(e.target.value)} onBlur={commit}
        onKeyDown={(e) => { if (e.key === "Enter") commit(); }} />
      {bad && <small className="bad">{step ? "A number" : "A whole number"} from {whole(min) === "1" && step ? step : whole(min)} to {whole(max)}</small>}
    </label>
  );
}

function Peel({ r }: { r: Result }) {
  const bars = peel(r), t = r.time;
  const x = scale([...bars.map((b) => b.value ?? 0), r.break_even, t.lo ?? 0, t.hi ?? 0]);
  const zero = x(0);
  return (
    <section className="panel">
      <h3>Where the reported saving goes</h3>
      <p className="soft">Minutes saved per case. Each row takes out one thing that is not the tool.</p>
      {bars.map((b, i) => {
        const last = i === bars.length - 1;
        return (
          <div className="peel" key={b.label}>
            <div><strong>{b.label}</strong><small>{b.lost}</small></div>
            <div className="track">
              <i className="zero" style={{ left: `${zero}%` }} />
              {b.value !== null && <i className={last ? "fill last" : "fill"}
                style={{ left: `${Math.min(zero, x(b.value))}%`, width: `${Math.abs(x(b.value) - zero)}%` }} />}
              {last && t.lo !== null && t.hi !== null && <i className="range" title={`Range ${t.lo.toFixed(1)} to ${t.hi.toFixed(1)} minutes`}
                style={{ left: `${x(t.lo)}%`, width: `${x(t.hi) - x(t.lo)}%` }} />}
              <i className="even" style={{ left: `${x(r.break_even)}%` }} title={`Pays for itself from ${r.break_even.toFixed(1)} minutes`} />
            </div>
            <div className="num">{b.value === null ? "none" : mins(b.value)}</div>
          </div>
        );
      })}
      <p className="legend"><span><i className="k-even" /> pays for itself from {r.break_even.toFixed(1)} min</span>
        {t.lo !== null && t.hi !== null && <span><i className="k-range" /> likely range {t.lo.toFixed(1)} to {t.hi.toFixed(1)} min</span>}</p>
      {t.by_reviewer.length > 0 && <details><summary>Each of the {t.by_reviewer.length} reviewers, with AI against without</summary>
        <div className="scroll"><table><thead><tr><th>Reviewer</th><th className="num">Minutes saved</th></tr></thead>
          <tbody>{t.by_reviewer.map((w) => <tr key={w.reviewer}><td>{w.reviewer}</td><td className="num">{w.saving.toFixed(1)}</td></tr>)}</tbody></table></div>
      </details>}
    </section>
  );
}

function Groups({ r, limit, onPilot, pilot }: { r: Result; limit: number; pilot: Pilot; onPilot: (p: Pilot) => void }) {
  const rows = [...r.groups.map((g) => ({ ...g, all: false })), { ...r.overall, group: r.left_out.length ? "Everyone still in" : "All members", all: true }];
  const hidden = r.overall.status === "within" && r.groups.some((g) => g.status === "worse");
  return (
    <section className="panel">
      <h3>Wrong results found by a second read</h3>
      <p className="soft">You accept at most {limit} more wrong results in 100 cases, for every member group.</p>
      <div className="scroll"><table>
        <thead><tr><th>Member group</th><th className="num">Usual way</th><th className="num">With AI</th><th className="num">AI could add up to</th><th>Answer</th></tr></thead>
        <tbody>
          {rows.map((g) => (
            <tr key={g.group} className={g.all ? "total" : ""}>
              <td>{g.group}</td>
              <td className="num">{rate(g.usual_wrong, g.usual_reads)}<small>{whole(g.usual_reads)} reads</small></td>
              <td className="num">{rate(g.ai_wrong, g.ai_reads)}<small>{whole(g.ai_reads)} reads</small></td>
              <td className="num">{g.hi === null ? "unknown" : `${(100 * g.hi).toFixed(1)} in 100`}</td>
              <td><span className={`badge ${g.status}`}>{READING[g.status]}</span>
                {g.more_reads > 0 && <small>{whole(g.more_reads)} more reads needed</small>}
                {!g.all && g.status !== "within" && r.groups.length > 1 &&
                <button className="link" onClick={() => onPilot({ ...pilot, left_out: [...r.left_out, g.group] })}>Leave out {g.group}</button>}</td>
            </tr>
          ))}
        </tbody>
      </table></div>
      {hidden && <p><strong>The average hides it.</strong> Across all members the pilot is within your limit.</p>}
      {r.left_out.map((g) => <p key={g}>{g} is left out and stays on the usual way.{" "}
        <button className="link" onClick={() => onPilot({ ...pilot, left_out: r.left_out.filter((x) => x !== g) })}>Put {g} back in</button></p>)}
      {r.left_out.length > 0 && <p className="soft">{whole(r.left_out_cases)} cases a year get no help from the tool, and the others must carry its whole running cost.</p>}
      <p className="soft">Only a group that is worse or unproven can be left out. Dropping slow kinds of case to make a pilot look good is not offered.</p>
      {r.warnings.map((w) => <p key={w} role="alert">{w}</p>)}
    </section>
  );
}

function Claims({ book, name, text, setText }: { book: Book; name: string; text: string; setText: (s: string) => void }) {
  const [out, setOut] = useState<Checked | null>(null);
  const [state, setState] = useState("");
  const stale = JSON.stringify([book.pilots, book.settings, text]);
  useEffect(() => { setOut(null); setState(""); }, [stale]);
  async function run() {
    setState("Reading…"); setOut(null);
    try { setOut(await call<Checked>("/api/claims", { book, pilot: name, text })); setState(""); }
    catch (e) { setState((e as Refused).message); }
  }
  return (
    <section className="panel">
      <h3>Check what the sponsor says</h3>
      <label>Paste the slide or the mail. The sample text is invented.
        <textarea rows={4} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} /></label>
      <div className="row"><button onClick={run} disabled={state === "Reading…" || text.trim().length < 5}>Check against the log</button>
        <span role="status" className="soft">{state}</span></div>
      {out && <>
        <p className="soft">{out.reader === "model" ? `A language model (${out.label}) and word rules looked for claims. ` : "Read by word rules, without a model. "}
          {out.problem} Code did the comparing.</p>
        {out.claims.length === 0 ? <p>No claim about results was found in this text.</p> :
          <div className="scroll"><table><thead><tr><th>They say</th><th>Answer</th><th>What the log says</th></tr></thead>
            <tbody>{out.claims.map((c, i) => <tr key={i}><td className="why">“{c.quote}”{c.found_by === "model" && <small>found by the model</small>}</td>
              <td><span className={`badge ${c.verdict}`}>{CLAIM[c.verdict]}</span></td><td className="why">{c.log_says}</td></tr>)}</tbody></table></div>}
        {out.thrown_out.length > 0 && <details><summary>{out.thrown_out.length} answers of the model were thrown out</summary>
          <ul>{out.thrown_out.map((t, i) => <li key={i}>{t}</li>)}</ul></details>}
      </>}
    </section>
  );
}

function FairTest({ book, name }: { book: Book; name: string }) {
  const [per, setPer] = useState(8);
  const [sheet, setSheet] = useState<Slot[] | null>(null);
  const [error, setError] = useState("");
  async function make() {
    setError("");
    try { setSheet((await call<{ sheet: Slot[] }>("/api/fair-test", { book, pilot: name, cases_per_kind: per })).sheet); }
    catch (e) { setError((e as Refused).message); }
  }
  return (
    <section className="panel">
      <h3>Make the next test fair</h3>
      <p>The sheet decides who gets AI, not the reviewer. In every 4 cases of a kind, 2 are worked with AI and 2 without.</p>
      <div className="row">
        <label>Cases of each kind per reviewer
          <select value={per} onChange={(e) => { setPer(Number(e.target.value)); setSheet(null); }}>{[4, 8, 12, 20, 40].map((n) => <option key={n}>{n}</option>)}</select></label>
        <button onClick={make}>Make the assignment sheet</button>
        {sheet && <a className="button" download="assignment-sheet.csv" href={`data:text/csv;charset=utf-8,${encodeURIComponent(sheetCsv(sheet))}`}>Download as CSV</a>}
      </div>
      {error && <p role="alert">{error}</p>}
      {sheet && <div className="scroll tall"><table><thead><tr><th>Reviewer</th><th>Kind of case</th><th>Next cases, in order</th></tr></thead>
        <tbody>{sheet.map((s) => <tr key={s.reviewer + s.case_type}><td>{s.reviewer}</td><td>{s.case_type}</td>
          <td className="order">{s.order.map((a, i) => <span key={i} className={a}>{a === "ai" ? "AI" : "usual"}</span>)}</td></tr>)}</tbody></table></div>}
    </section>
  );
}

export function Detail({ r, pilot, book, about, claim, setClaim, onPilot }: {
  r: Result; pilot: Pilot; book: Book; about: string; claim: string; setClaim: (s: string) => void; onPilot: (p: Pilot) => void;
}) {
  return (
    <div id="detail">
      <h2>{r.name} <span className={`badge ${r.verdict}`}>{r.label}</span></h2>
      <p className="soft">{about} {whole(r.cases)} cases in the log.</p>
      <div className="cols">
        <Peel r={r} />
        <Groups r={r} limit={book.settings.limit_points} pilot={pilot} onPilot={onPilot} />
      </div>
      <div className="cols">
        <section className="panel">
          <h3>What it must earn</h3>
          <div className="row">
            <NumberField label="Cases a year" value={pilot.annual_cases} min={1} max={100_000_000} onChange={(n) => onPilot({ ...pilot, annual_cases: n })} />
            <NumberField label="Staff cost per hour, $" value={pilot.hourly_rate} min={1} max={2000} step={1} onChange={(n) => onPilot({ ...pilot, hourly_rate: n })} />
            <NumberField label="Running cost a year, $" value={pilot.yearly_cost} min={0} max={1_000_000_000} onChange={(n) => onPilot({ ...pilot, yearly_cost: n })} />
          </div>
          <p>{r.hours_year === null ? "Without a fair comparison there is no yearly figure." :
            <>{whole(r.hours_year)} hours a year by a fair count, against {whole(r.reported_hours ?? 0)} as reported. After the running cost that is {money(r.net_year ?? 0)} a year.</>}</p>
          {r.pays_below_cost !== null && <p>The time saving would be proven at a running cost under <strong>{money(Math.floor(r.pays_below_cost))}</strong>.</p>}
        </section>
        <Claims book={book} name={r.name} text={claim} setText={setClaim} />
      </div>
      {(r.verdict === "test" || r.verdict === "redo") && <FairTest key={r.name} book={book} name={r.name} />}
    </div>
  );
}
