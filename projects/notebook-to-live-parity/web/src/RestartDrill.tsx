import { useEffect, useRef, useState } from "react";
import { ask } from "./engine";
import type { Drill, Report, Settings } from "./types";
import { drillLines, signed, stamp } from "./view";

type Props = {
  report: Report; fixed: boolean[]; settings: Settings; snapshots: boolean;
  start: number; onPolicy: (snapshots: boolean) => void;
};

export function RestartDrill({ report, fixed, settings, snapshots, start, onPolicy }: Props) {
  const [at, setAt] = useState(start);
  const [down, setDown] = useState(15);
  const [damaged, setDamaged] = useState(false);
  const [result, setResult] = useState<{ drill: Drill; snapshots: boolean } | null>(null);
  const [error, setError] = useState("");
  const index = Math.min(at, report.times.length - 2);

  // A result belongs to the settings it was made with, also when it arrives after they changed.
  const asked = useRef(0);
  const forget = () => { asked.current++; setResult(null); };
  useEffect(forget, [fixed, settings, snapshots, report.times.length]);

  const run = async () => {
    setError("");
    const id = ++asked.current;
    try {
      const drill = await ask<Drill>({ op: "drill", fixed, settings, snapshots, damaged: snapshots && damaged, crash: report.times[index], down });
      if (id === asked.current) setResult({ drill, snapshots });
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const bad = result && (result.drill.wrong > 0 || result.drill.unknown.length > 0);

  return (
    <section>
      <h2>Restart drill</h2>
      <p className="lead">Stop the live engine in the middle of the run and see whether it decides the same after it comes back.</p>
      <fieldset>
        <legend>After a restart the port</legend>
        <label><input type="radio" name="policy" checked={!snapshots} onChange={() => onPolicy(false)} /> starts empty, as the first port does</label>
        <label><input type="radio" name="policy" checked={snapshots} onChange={() => onPolicy(true)} /> loads the last snapshot, replays what it missed, and asks the venue what it holds</label>
        {snapshots && (
          <label className="sub"><input type="checkbox" checked={damaged} onChange={(e) => { setDamaged(e.target.checked); forget(); }} /> damage the last snapshot first</label>
        )}
      </fieldset>
      <div className="row wide">
        <label className="grow">Stop at <b>{stamp(report.times[index])}</b>
          <input type="range" min={0} max={report.times.length - 2} value={index} onChange={(e) => { setAt(Number(e.target.value)); forget(); }} />
        </label>
        <label>Down for{" "}
          <select value={down} onChange={(e) => { setDown(Number(e.target.value)); forget(); }}>
            <option value={15}>15 min</option><option value={60}>1 hour</option><option value={240}>4 hours</option>
          </select>
        </label>
        <button className="main" onClick={run}>Stop and restart</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {result && (
        <div className={`outcome ${bad ? "stop" : "go"}`} role="status">
          <h3>{bad ? "✕ The restart changed the trading" : "✓ The restart changed no later decision"}</h3>
          <ul>{drillLines(result.drill, report.symbols, result.snapshots).map((l) => <li key={l}>{l}</li>)}</ul>
          <p>Result against a run without the stop: <b>{signed(result.drill.cost)}</b>{bad ? "." : result.drill.missed ? ", from the bars it could not trade while down." : "."}</p>
        </div>
      )}
    </section>
  );
}
