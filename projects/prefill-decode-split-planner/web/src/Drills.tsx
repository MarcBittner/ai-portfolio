import { useEffect, useRef, useState } from "react";
import { Pool } from "./pool";
import type { Ready } from "./setup";
import { layoutName, rateText, seconds } from "./words";
import type { Full, Reply } from "./worker";

const DOWN = 60;
const COLUMNS = ["Requests hit", "Prompt tokens computed again", "Longest silence in an answer", "On time, next 30 s", "Back to normal after"];

export function Drills({ full, ready }: { full: Full; ready: Ready }) {
  const [got, setGot] = useState<Reply["drill"] | null>(null);
  const [load, setLoad] = useState(0.9);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState("");
  const pool = useRef(new Pool(1));
  useEffect(() => () => pool.current.clear(), []);

  const run = (load: number) => {
    setLoad(load);
    setBusy(true);
    setFailed("");
    pool.current.run({ kind: "drill", fleet: ready.fleet, trace: ready.traces[0], best: full.verdict.best, down: DOWN, load })
      .then(setGot, (e: Error) => setFailed(e.message)).finally(() => setBusy(false));
  };
  const pc = (v: number) => `${Math.floor(100 * v)}%`;
  const kept = got?.rows.find((r) => r.name.includes("kept")), freed = got?.rows.find((r) => r.name.includes("freed"));
  const l = full.verdict.best.split.layout;
  const alone = l.kind === "split" ? [["prefill", l.prefill], ["decode", l.decode]].filter(([, n]) => n === 1).map(([name]) => name) : [];
  return (
    <section>
      <h2>What breaks when a server dies?</h2>
      <p>Both layouts get the same traffic. One server dies in the middle of it and is back after {DOWN} seconds.</p>
      <label className="field load"><span>Traffic, as a share of what the weaker layout can hold</span>
        <select value={load} disabled={busy} onChange={(e) => (got ? run(Number(e.target.value)) : setLoad(Number(e.target.value)))}>
          {[0.5, 0.75, 0.9, 1].map((v) => <option key={v} value={v}>{v * 100}%</option>)}</select></label>
      {!got && <button className="main" disabled={busy} onClick={() => run(load)}>{busy ? "Running the drills…" : "Kill a server"}</button>}
      {failed && <p className="problem" role="alert">{failed}</p>}
      {got && <>
        <div className="scroll"><table className="drills">
          <thead><tr><th>At {rateText(got.rate)} requests a second</th>{COLUMNS.map((c) => <th key={c}>{c}</th>)}</tr></thead>
          <tbody>{got.rows.map((r) => <tr key={r.name}><th>{r.name}<div className="quiet">{layoutName(r.layout)}</div></th>
            <td data-name={COLUMNS[0]}>{r.hit}</td><td data-name={COLUMNS[1]}>{Math.round(r.tokens).toLocaleString("en-US")}</td><td data-name={COLUMNS[2]}>{r.pause ? seconds(r.pause) : "none"}</td>
            <td data-name={COLUMNS[3]} className={r.after < 0.9 ? "bad" : ""}>{pc(r.after)}</td><td data-name={COLUMNS[4]}>{r.settled === null ? "not within 3 minutes" : r.settled === 0 ? "at once" : seconds(r.settled)}</td></tr>)}</tbody>
        </table></div>
        {kept && freed && <p>{kept.tokens < freed.tokens
          ? `Keeping the sent KV cache on the prefill server saves ${Math.round(100 * (1 - kept.tokens / freed.tokens))}% of the repeated prompt work. It needs memory there until the answer ends, and gives way when a new prompt needs the room.`
          : "Keeping the sent KV cache on the prefill server saves nothing here."}{kept.pause > freed.pause && " Yet the longest silence does not get shorter: over this network, sending the copy again is as slow as computing it."}</p>}
        {alone.length > 0 && <p>This split has a single {alone.join(" and a single ")} server. While it is down, new requests get no answer.</p>}
        <p className="quiet">A dead prefill server takes its queue, its prefix cache and each KV cache it is still sending. A dead decode server takes the caches of all running answers. Text already sent to the client is kept and becomes part of the prompt. The router is taken to notice at once: add the time of your own health check.</p>
      </>}
    </section>
  );
}
