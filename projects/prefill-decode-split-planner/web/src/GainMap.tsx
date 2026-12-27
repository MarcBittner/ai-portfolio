import { useEffect, useRef, useState } from "react";
import { gain, type Answer } from "./plan";
import { Pool } from "./pool";
import { OUTPUTS, PROMPTS, type Ready, type Setup } from "./setup";
import { percent } from "./words";

const short = (n: number) => (n >= 1000 ? `${n / 1000}k` : String(n));
const key = (p: number, o: number) => `${p}/${o}`;

export function GainMap({ setup, ready, onPick }: { setup: Setup; ready: Ready; onPick: (s: Setup) => void }) {
  const [cells, setCells] = useState<Record<string, Answer>>({});
  const [state, setState] = useState<"" | "drawing" | "done">("");
  const [failed, setFailed] = useState("");
  const pool = useRef(new Pool(Math.max(1, Math.min(4, (navigator.hardwareConcurrency || 2) - 1))));
  const w = setup.workload;
  // Everything the map depends on; the prompt and answer lengths are its axes.
  const basis = JSON.stringify([ready.fleet, w.cachedShare, w.spread]);
  useEffect(() => {
    setCells({});
    setState("");
    setFailed("");
    return () => pool.current.clear();
  }, [basis]);

  const draw = () => {
    pool.current.clear();
    setCells({});
    setState("drawing");
    setFailed("");
    const jobs = OUTPUTS.flatMap((output) => PROMPTS.map((prompt) =>
      pool.current.run({ kind: "cell", fleet: ready.fleet, workload: { ...w, prompt, output } })
        .then((a) => setCells((c) => ({ ...c, [key(prompt, output)]: a })))));
    Promise.all(jobs).then(() => setState("done"), (e: Error) => {
      pool.current.clear();
      setCells({});
      setState("");
      setFailed(e.message);
    });
  };

  const values = Object.values(cells), wins = values.filter((a) => gain(a) >= setup.margin).length;
  return (
    <section>
      <h2>Where does splitting pay?</h2>
      <p>The same model, fleet and limits, over prompt and answer length. {Math.round(w.cachedShare * 100)}% of each prompt is cached.</p>
      {state === "" ? <button className="main" onClick={draw}>Draw the map</button>
        : <p aria-live="polite">{state === "drawing" ? `${values.length} of ${PROMPTS.length * OUTPUTS.length} cases compared…`
          : `The split gains at least ${setup.margin}% in ${wins} of ${values.length} cases. Press one to load it.`}</p>}
      {failed && <p className="problem" role="alert">{failed}</p>}
      {state && <div className="scroll"><table className="map">
        <thead><tr><th>Answer</th>{PROMPTS.map((p) => <th key={p}>{short(p)}</th>)}</tr></thead>
        <tbody>{OUTPUTS.map((o) => <tr key={o}><th>{short(o)}</th>{PROMPTS.map((p) => {
          const a = cells[key(p, o)];
          if (!a) return <td key={p} className="wait">…</td>;
          const g = gain(a), none = !a.split.rate && !a.together.rate;
          const look = none ? "none" : g >= setup.margin ? "split" : g <= -setup.margin ? "together" : "even";
          return <td key={p}><button className={look} title={none ? "Neither meets the limits" : undefined}
            aria-label={`Prompt ${p}, answer ${o}: ${none ? "neither meets the limits" : percent(g)}`}
            onClick={() => { onPick({ ...setup, log: "", workload: { ...w, prompt: p, output: o, id: "own", name: "Own" } }); scrollTo({ top: 0, behavior: "smooth" }); }}>
            {none ? "neither" : g === Infinity ? "split only" : percent(g)}</button></td>;
        })}</tr>)}</tbody>
      </table>
      <p className="quiet">Columns: prompt tokens. Rows: answer tokens. Green: split wins. Amber: together wins. Grey: within {setup.margin}%. One drawn trace per case.</p></div>}
    </section>
  );
}
