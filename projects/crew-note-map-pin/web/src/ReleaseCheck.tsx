import { Fragment, useEffect, useState } from "react";
import type { Look } from "./App";
import { call } from "./api";
import type { Row, Settings, TestNote, Trial } from "./types";

type Props = {
  model: boolean; added: TestNote[]; settings: Settings; notes: TestNote[];
  onUse: (s: Settings) => void; onRemove: () => void; onLook: (l: Look) => void;
};
const same = (a: Settings, b: Settings) => (Object.keys(a) as (keyof Settings)[]).every((k) => a[k] === b[k]);

export function ReleaseCheck({ model, added, settings, notes, onUse, onRemove, onLook }: Props) {
  const [target, setTarget] = useState(5);
  const [limit, setLimit] = useState(60);
  const [own, setOwn] = useState(settings);
  const [byModel, setByModel] = useState(false);
  const [trial, setTrial] = useState<Trial>();
  const [open, setOpen] = useState<{ key: string; what: "wrong" | "asked" } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [again, setAgain] = useState(0);

  useEffect(() => {
    const stop = new AbortController();
    const wait = setTimeout(() => {
      setBusy(true);
      call<Trial>("/api/trial", { now: settings, own: same(own, settings) ? null : own, target_pct: target, ask_limit_pct: limit, use_model: byModel, added },
        stop.signal).then((t) => { setTrial(t); setError(""); }).catch((e) => stop.signal.aborted || setError(e.message))
        .finally(() => stop.signal.aborted || setBusy(false));
    }, 150);
    return () => { clearTimeout(wait); stop.abort(); };
  }, [settings, own, target, limit, byModel, added, again]);

  const every = [...notes, ...added];
  const list = (row: Row, what: "wrong" | "asked") => row.results.filter((r) => r.result === what).map((r) => {
    const test = every.find((n) => String(n.id) === String(r.id));
    return test && <li key={r.id}><span>“{test.text}” Meant <b>{test.meant}</b>{r.asset && <>, pinned <b>{r.asset}</b></>}.</span>
      <button onClick={() => onLook({ test, settings: row.settings, plan: row.name })}>Open note {r.id} on the map</button></li>;
  });

  return (
    <main className="release">
      <h2>Which change to the note reader may go out?</h2>
      <p>Each change is run on {trial?.total ?? notes.length + added.length} test notes whose right asset is known. A change that sets one wrong pin is held,
        whatever it saves. {trial && <>A map that only takes the pin nearest to the phone is wrong on {trial.nearest.wrong} of
        the {trial.nearest.with_phone} notes that came with a position.</>}</p>
      <div className="limits">
        <label>Share of wrong pins you accept<select value={target} onChange={(e) => setTarget(Number(e.target.value))}>
          {[1, 2, 5, 10, 15, 20].map((v) => <option key={v} value={v}>under {v}%</option>)}</select></label>
        <label>Notes that may come back as a question<select value={limit} onChange={(e) => setLimit(Number(e.target.value))}>
          {[20, 30, 40, 50, 60, 80].map((v) => <option key={v} value={v}>up to {v}%</option>)}</select></label>
        {model && <label>Notes are read by<select value={byModel ? "model" : "rules"} onChange={(e) => setByModel(e.target.value === "model")}>
          <option value="rules">fixed rules</option><option value="model">model and fixed rules</option></select></label>}
        {added.length > 0 && <button onClick={onRemove}>Remove my {added.length === 1 ? "note" : `${added.length} notes`} from the test</button>}
      </div>
      {error && <p className="bad" role="alert">{error} <button onClick={() => setAgain((n) => n + 1)}>Run again</button></p>}
      {!trial ? <p>{error ? "" : "Running the test notes."}</p> : <>
        <div className={`scroll${busy ? " busy" : ""}`}><table className="plans">
          <thead><tr><th>Change</th><th>Right pins</th><th>Wrong pins</th><th>Questions</th><th>Advice</th><th></th></tr></thead>
          <tbody>{trial.rows.map((r) => <Fragment key={r.key}>
            <tr className={r.verdict.split(/[ ,]/)[0].toLowerCase()}>
              <td><b>{r.name}</b><small>{r.why}</small></td><td className="num" data-h="Right pins">{r.right}</td>
              <td className={r.wrong ? "num wrong" : "num"} data-h="Wrong pins">{r.wrong}</td><td className="num" data-h="Questions">{r.asked}</td>
              <td><b className="chip">{r.verdict}</b><small>{r.reason}</small></td>
              <td className="do">
                {r.wrong > 0 && <button aria-expanded={open?.key === r.key && open.what === "wrong"}
                  onClick={() => setOpen(open?.key === r.key && open.what === "wrong" ? null : { key: r.key, what: "wrong" })}>Show wrong pins</button>}
                {r.asked > 0 && <button aria-expanded={open?.key === r.key && open.what === "asked"}
                  onClick={() => setOpen(open?.key === r.key && open.what === "asked" ? null : { key: r.key, what: "asked" })}>Show questions</button>}
                {r.key !== "now" && r.verdict.startsWith("Ship") && <button className="primary" onClick={() => { onUse(r.settings); setOwn(r.settings); }}>Use this change</button>}
              </td>
            </tr>
            {open?.key === r.key && <tr className="more"><td colSpan={6}><ul>{list(r, open.what)}</ul></td></tr>}
          </Fragment>)}</tbody>
        </table></div>
        {byModel && <p className="small">{trial.by_model} of {trial.total} notes were read by the model. The rest fell back to fixed rules.</p>}
      </>}
      <h3>Try your own settings</h3>
      <div className="knobs">
        <label>Slack on a spoken distance: <b>{own.distance_pct}%</b>
          <input type="range" min={0} max={60} step={5} value={own.distance_pct} onChange={(e) => setOwn({ ...own, distance_pct: Number(e.target.value) })} /></label>
        <label>The next asset must miss by: <b>{own.gap} m</b>
          <input type="range" min={0} max={200} step={10} value={own.gap} onChange={(e) => setOwn({ ...own, gap: Number(e.target.value) })} /></label>
        <label>How far off a crew may stand: <b>{own.standoff} m</b>
          <input type="range" min={0} max={500} step={25} value={own.standoff} onChange={(e) => setOwn({ ...own, standoff: Number(e.target.value) })} /></label>
        <label className="check"><input type="checkbox" checked={own.words_first} onChange={(e) => setOwn({ ...own, words_first: e.target.checked })} />
          Let the words overrule the phone</label>
      </div>
      <p className="small">Settings that differ from the ones in use appear as a row in the table. The test notes are invented, and some were written to break a
        change that looks good. Real use needs your own notes: settle a crew note, then press “Add to test notes”.</p>
    </main>
  );
}
