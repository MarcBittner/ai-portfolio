"use client";
import { useEffect, useState } from "react";
import { Pairs, Trend } from "./Charts";
import { Cell, Detail, Line, money, runLabel, sentence, signed, State, View } from "./lib";
import { post } from "./api";

export const MARK = { ok: "✓", no: "≠", wait: "!", bad: "✕" } as const;

export function Says({ line }: { line: Line }) {
  return <><b>{sentence(line)}</b>{line.low !== null && <span className="dim range"> ({signed(line.low)} to {signed(line.high!)})</span>}</>;
}

const METHOD: Record<string, string> = {
  as_is: "v4 as it comes", bridge: "v4, put back on v3’s scale", rescore: "v4 for all weeks", keep: "v3 for all weeks", new_series: "v4, new series",
};

type Props = {
  view: View; cell: Cell; state: State; customer: string; busy: boolean; error: string; onCustomer: (c: string) => void;
  onRelease: (id: string) => void; onTakeBack: (id: string) => void; onRun: (id: string, timeout: boolean) => void; onMissing: (id: string) => void;
};

export default function Skill({ view, cell, state, customer, busy, error, onCustomer, onRelease, onTakeBack, onRun, onMissing }: Props) {
  const [detail, setDetail] = useState<{ key: string; got: Detail } | null>(null);
  const [timeout_, setTimeout_] = useState(false);
  const [note, setNote] = useState<{ key: string; text: string; why: string } | null>(null);
  const [writing, setWriting] = useState(false);
  const key = JSON.stringify([cell.id, state.runs, state.tolerance, state.start, state.csv?.length]);
  useEffect(() => {
    let live = true;
    post<Detail>("/api/detail", { state, cell: cell.id }).then((got) => live && setDetail({ key, got }), () => live && setDetail(null));
    return () => { live = false; };
    // The key holds all parts of the state that change the answer.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  const shown = cell.lines.some((l) => l.customer === customer) ? customer : cell.lines[0].customer;
  const points = detail?.got.series[shown];
  const noteKey = key + shown + state.released.join();
  const miss = detail?.got.one_bridge_miss;

  async function write() {
    setWriting(true);
    try {
      const got = await post<{ text: string; why: string }>("/api/note", { state, cell: cell.id, customer: shown });
      setNote({ key: noteKey, ...got });
    } catch (e) {
      setNote({ key: noteKey, text: "", why: (e as Error).message });
    }
    setWriting(false);
  }

  return (
    <section className="skill" id="skill" aria-label="Chosen skill">
      <p className="kicker">{cell.work} teams</p>
      <h2>{cell.skill}: {cell.released ? "released" : cell.label.charAt(0).toLowerCase() + cell.label.slice(1)}</h2>
      <p>{cell.say}</p>
      <div className="actions">
        {cell.job && cell.job.todo > 0 && (view.sample ? <>
          <button disabled={busy} onClick={() => { onRun(cell.id, timeout_); setTimeout_(false); }}>{runLabel(cell)}</button>
          <span className="dim">{money((cell.job.todo - cell.job.done) * state.price)}</span>
          <label className="tick-box"><input type="checkbox" checked={timeout_} onChange={(e) => setTimeout_(e.target.checked)} />The scoring service times out on the way</label>
        </> : <button disabled={busy} onClick={() => onMissing(cell.id)}>Download the {cell.job.todo} scores to fill in</button>)}
        {cell.ready && !cell.released && <button disabled={busy} onClick={() => onRelease(cell.id)}>Release this skill</button>}
        {cell.released && <button className="quiet" disabled={busy} onClick={() => onTakeBack(cell.id)}>Take this release back</button>}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {!error && cell.job && cell.job.done > 0 && <p className="bad-note"><b>{cell.job.done} of {cell.job.todo} scores are in.</b> The page stays at week {view.start - 1} until the last one is in, so no line mixes two scales.</p>}
      {!view.sample && cell.job && cell.job.todo > 0 && <p className="dim">Fill in the empty column, put the rows into your table in place of the old ones, and paste the table again.</p>}

      <h3>Why</h3>
      <ul className="checks">{cell.checks.map((c) => <li key={c.name} className={c.state}><span aria-hidden>{MARK[c.state]}</span><div><b>{c.name}.</b> {c.text}</div></li>)}</ul>
      {miss !== null && miss !== undefined && Math.abs(miss) > state.tolerance &&
        <p>One bridge for all kinds of work would read {cell.work} <b>{Math.abs(miss).toFixed(1)} points too {miss > 0 ? "high" : "low"}</b>. That is why each kind of work has its own decision.</p>}

      <h3>What the leader pages say, weeks {view.start} to {view.last} against {view.start - 4} to {view.start - 1}</h3>
      <div className="scroll"><table>
        <thead><tr><th>Customer</th><th>If v4 went out unchanged</th><th>With this decision</th></tr></thead>
        <tbody>{cell.lines.map((l) => (
          <tr key={l.customer} className={l.customer === shown ? "on" : ""}>
            <td><button className="link" aria-pressed={l.customer === shown} onClick={() => onCustomer(l.customer)}>{l.customer}</button></td>
            <td><Says line={l.raw} /></td>
            <td>{l.plan ? <><Says line={l.plan} /><br /><span className="dim">{METHOD[l.plan.method]}</span></> : <span className="dim">Held at week {view.start - 1}</span>}</td>
          </tr>))}</tbody>
      </table></div>

      <h3>{shown}, week by week</h3>
      {points === undefined ? <p className="dim">Loading the chart.</p> : points.length ? <Trend points={points} start={view.start} bridged={cell.verdict === "bridge"} /> : <p className="dim">Hidden, fewer than 5 people.</p>}

      {cell.released && <div className="note">
        <button className="quiet" disabled={writing} onClick={write}>{writing ? "Writing" : `Write the note to ${shown}’s leaders`}</button>
        {note?.key === noteKey && <>{note.text && <blockquote>{note.text}</blockquote>}<p className="dim" role="status">{note.why}</p></>}
      </div>}

      {!!detail?.got.pairs.length && <><h3>The same sessions under both judges</h3>
        <Pairs detail={detail.got} line={cell.bridge && cell.verdict !== "as_is" && cell.verdict !== "keep" ? cell.bridge : null} /></>}
    </section>
  );
}
