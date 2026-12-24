import { useState } from "react";
import type { Comparison, Option, Settings } from "./types";
import { days, findOption, homes, names, span } from "./view";

interface Props {
  data: Comparison | null; busy: boolean; repaired: boolean; retry: () => void; error: string; settings: Settings; target: number; total: number;
  addresses: Record<string, string>; change: (s: Settings) => void;
}

function NumberField({ label, value, min, max, step, set }:
  { label: string; value: number; min: number; max: number; step: number; set: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  const [seen, setSeen] = useState(value);
  if (seen !== value) { setSeen(value); setText(String(value)); }
  const ok = (t: string) => t.trim() !== "" && Number(t) >= min && Number(t) <= max;
  return (
    <label>{label}
      <input type="number" value={text} min={min} max={max} step={step} aria-invalid={!ok(text)}
        onChange={(e) => {
          setText(e.target.value);
          if (ok(e.target.value)) { setSeen(Number(e.target.value)); set(Number(e.target.value)); }
        }} />
      {!ok(text) && <small className="bad">{min} to {max}</small>}
    </label>
  );
}

export default function ChangeView({ data, busy, repaired, retry, error, settings, target, total, addresses, change }: Props) {
  const [mix, setMix] = useState<string[]>(["retry"]);
  const list = (ids: string[]) => ids.map((h) => addresses[h] ?? h).join(", ");
  const inputs = (
    <fieldset className="inputs">
      <legend>What it costs and what is allowed</legend>
      <NumberField label="Store reads allowed, times today" value={settings.read_limit} min={1} max={1000} step={1}
        set={(n) => change({ ...settings, read_limit: n })} />
      <label>Compare with the feed every
        <select value={settings.sweep_min} onChange={(e) => change({ ...settings, sweep_min: Number(e.target.value) })}>
          {[1, 2, 5, 10, 15].map((m) => <option key={m} value={m}>{m} min</option>)}
        </select>
      </label>
      {data && Object.entries(data.changes).map(([key, c]) => (
        <NumberField key={key} label={`Days: ${c.name}`} value={settings.days[key]} min={0} max={100} step={0.5}
          set={(n) => change({ ...settings, days: { ...settings.days, [key]: n } })} />
      ))}
    </fieldset>
  );
  if (error) return <><div className="alert" role="alert"><span>{error}</span><button onClick={retry}>Try again</button></div>{inputs}</>;
  if (!data) return <p role="status">Replaying the log under 32 sets of changes. A full log takes a few seconds.</p>;

  const today = data.options[0], best = data.best && findOption(data, data.best.changes), mine = findOption(data, mix);
  const rows: [string, Option][] = [["Today", today]];
  for (const key of Object.keys(data.changes)) rows.push([data.changes[key].name, findOption(data, [key])]);
  if (best && best.changes.length > 1) rows.push([names(data, best.changes), best]);
  const note = (o: Option) => !o.in_reads ? "Reads the store too often"
    : o.breaks.length ? `Breaks ${homes(o.breaks.length)} that had been on time`
    : o === best ? "Advised" : o.late.length ? "" : "Meets the target";

  return (
    <div className={busy ? "change working" : "change"} aria-busy={busy}>
      <section className="advice" aria-live="polite">
        {best ? <>
          <h2>{!best.changes.length ? "Change nothing for this target"
            : data.met ? `Build this: ${names(data, best.changes)}` : `Closest you can get: ${names(data, best.changes)}`}</h2>
          <p className="big">{days(best.days)} of work. Homes wrong for more than {span(target)} during the log: {best.late.length} of
            {" "}{total}, instead of {today.late.length}.</p>
          {repaired && <p>This replays the log as it was recorded. The repairs you ran are not in it.</p>}
          {best.late.length > 0 && <p><b>Still late:</b> {list(best.late)}.</p>}
          {best.changes.length > 1 && <ul>{data.parts.map((p) => (
            <li key={p.change}><b>{data.changes[p.change].name}.</b> {data.changes[p.change].text} Without
              it, {homes(p.late_without.length)} would be late.</li>))}</ul>}
          {best.changes.length === 1 && <p>{data.changes[best.changes[0]].text}</p>}
          {data.why.map((w) => <p key={w}>{w}</p>)}
        </> : <>
          <h2>No advice for this log</h2>
          <p>The replay without changes gave back {data.reproduced} of {data.log_lines} lines
            {data.extra > 0 && ` and ${data.extra} lines the log does not have`}
            {data.first_difference !== null && `. The first line it could not explain is line ${data.first_difference}`}. A
            replay that cannot repeat what happened cannot say what would have helped. The trace of each home is not affected.</p>
        </>}
        {best && <p className="proof">Replay check: {data.reproduced} of {data.log_lines} log lines came out the same with no change
          switched on.{data.undecided.length > 0 && ` Left out, because the feed contradicts itself: ${list(data.undecided)}.`}</p>}
      </section>

      {inputs}

      {best && <>
        <section>
          <h3>The same hour, replayed</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Change</th><th>Days</th><th>Homes late</th><th>Page views with old data</th><th>Store reads</th></tr></thead>
              <tbody>{rows.map(([label, o], i) => (
                <tr key={i} className={o === best ? "best" : o.breaks.length ? "breaks" : ""}>
                  <th>{label}{note(o) && <small>{note(o)}</small>}</th><td>{o.days}</td><td>{o.late.length}</td><td>{o.wrong_views}</td><td>{o.read_multiple}x</td>
                </tr>))}</tbody>
            </table>
          </div>
        </section>
        <section className="mix">
          <h3>Try your own mix</h3>
          <div className="checks">{Object.entries(data.changes).map(([key, c]) => (
            <label key={key}><input type="checkbox" checked={mix.includes(key)}
              onChange={(e) => setMix(e.target.checked ? [...mix, key] : mix.filter((k) => k !== key))} />
              <span><b>{c.name}</b> {c.text}</span></label>))}</div>
          <p aria-live="polite"><b>{homes(mine.late.length)} late</b>, {days(mine.days)}, {mine.wrong_views} page views with old
            data, {mine.read_multiple}x the store reads. {note(mine)}{note(mine) && "."}
            {mine.late.length > 0 && <> Late: {list(mine.late)}.</>}</p>
          {mine.breaks.length > 0 && <p className="result bad">Worse than today for {list(mine.breaks)}.
            {mix.includes("retry") && !mix.includes("version_check") && ` The second attempt writes an old version over a newer
              one. Add ${data.changes.version_check.name} to stop that.`}</p>}
        </section>
        <details><summary>The write statement, today and with {data.changes.version_check.name}</summary>
          <div className="scroll"><pre>{data.sql.today}</pre><pre>{data.sql.version_check}</pre></div></details>
      </>}
    </div>
  );
}
