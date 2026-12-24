import { useEffect, useRef } from "react";
import { PILE } from "./BladeMap";
import { acceptProblem, type BladeState } from "./core/engine";
import { STEPS, STEP_NAME, type Dataset, type Inspection } from "./core/types";

interface Props {
  blade: BladeState;
  ds: Dataset;
  station: string;
  mode: string;
  onResult: (result: "accept" | "reject") => void;
  onReport: () => void;
  onClose: () => void;
}

export function BladePanel({ blade: b, ds, station, mode, onResult, onReport, onClose }: Props) {
  const box = useRef<HTMLElement>(null);
  useEffect(() => {
    // Braces matter: newer browsers return a promise here, and React would take it for a cleanup function.
    void box.current?.scrollIntoView({ block: "nearest" });
  }, [b.serial]);
  const note = (i: Inspection) => {
    const problem = i.result === "accept" ? acceptProblem(ds, mode, i) : "";
    return problem && ` (${problem})`;
  };
  const seen = ds.inspections.filter((i) => i.serial === b.serial).sort((x, y) => x.at.localeCompare(y.at));
  return (
    <section ref={box} className="panel blade" aria-label={`Blade ${b.serial}`}>
      <div className="row between">
        <h2>Blade {b.serial}: {PILE[b.status]}</h2>
        <button className="quiet" onClick={onClose}>Close</button>
      </div>
      <p>{b.why}</p>
      <p className="soft">
        {b.part}. {STEPS.map((s) => `${STEP_NAME[s]} ${b[s]}${s === "furnace" ? ` run ${b.run}` : ""}`).join(", ")}.
        {b.location === "shipped" ? ` Shipped to ${b.customer}.` : " In house."}
      </p>
      <ul className="plain">
        {seen.map((i, n) => <li key={n}>{i.at} {i.station}: {i.result}, after {STEP_NAME[i.after]}{note(i)}</li>)}
        {seen.length === 0 && <li>No inspection on record.</li>}
      </ul>
      {b.status !== "defect" && (
        <div className="row">
          {b.location === "in_house" ? (
            <>
              <button className="quiet" onClick={() => onResult("accept")}>{station} accepts it</button>
              <button className="quiet" onClick={() => onResult("reject")}>{station} finds the defect</button>
            </>
          ) : <button className="quiet" onClick={onReport}>Customer reports the defect</button>}
        </div>
      )}
    </section>
  );
}
