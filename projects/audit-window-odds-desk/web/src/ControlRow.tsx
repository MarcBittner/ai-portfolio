import { useState } from "react";
import { call } from "./api";
import type { Control, Desk, Files } from "./types";
import { day, monthMarks, pct, plural, weekState } from "./view";

type Props = {
  c: Control; desk: Desk; months: boolean; cost: string; fixed: boolean; files: Files | null; open: boolean;
  onOpen: () => void; onFix: () => void; onCost: (v: string) => void;
};

export function Weeks({ c, desk }: { c: Control; desk: Desk }) {
  return (
    <div className="weeks" style={{ gridTemplateColumns: `repeat(${c.weeks.length}, minmax(0, 1fr))` }} role="img"
      aria-label={`${plural(c.failed, "failure")} on record in the chosen window`}>
      {c.weeks.map(([n, bad], i) => {
        const state = weekState(desk.first, i, desk.chosen.start, desk.chosen.end, desk.today);
        return (
          <i key={i} className={`${state} ${bad ? "bad" : n ? "some" : ""}`} title={state === "ahead" ? "Still to come" : `Week ${i + 1}: ${plural(n, "record")}, ${plural(bad, "failure")}`} />
        );
      })}
    </div>
  );
}

export function Months({ desk }: { desk: Desk }) {
  const n = desk.controls[0].weeks.length;
  return (
    <div className="weeks months" style={{ gridTemplateColumns: `repeat(${n}, minmax(0, 1fr))` }} aria-hidden>
      {monthMarks(desk.first, n).map((m) => <span key={m.week} style={{ gridColumnStart: m.week + 1 }}>{m.name}</span>)}
    </div>
  );
}

export function ControlRow({ c, desk, months, cost, fixed, files, open, onOpen, onFix, onCost }: Props) {
  const [late, setLate] = useState<Record<string, string>>({});
  const tryLate = async (id: string) => {
    try {
      const r = await call<{ ok: boolean; reason: string }>("/api/late-evidence", { control: c.id, id, today: desk.today, files });
      setLate((l) => ({ ...l, [id]: r.ok ? "Passes now" : `Still a failure: ${r.reason}` }));
    } catch (e) {
      setLate((l) => ({ ...l, [id]: (e as Error).message }));
    }
  };
  return (
    <div className={`control ${open ? "open" : ""}`}>
      <div className="who">
        <h3>{c.name}</h3>
        <small>{c.id}, {c.criteria}, {c.iso}</small>
        <button className="link" onClick={onOpen} aria-expanded={open}>{open ? (c.failed ? "Hide failures" : "Hide the rule") : c.failed ? `Show failures (${c.failed})` : "Show the rule"}</button>
      </div>
      <div className="when">
        {months && <Months desk={desk} />}
        <Weeks c={c} desk={desk} />
        <small>
          {plural(c.population, "record")} by the end, {c.failures} of them failures{c.coming > 0 ? ` (${c.coming} still to come)` : ""}. Sample size {c.sample}.
        </small>
      </div>
      <div className="odds">
        <b>{pct(c.fails)}</b>
        <small>{c.qualifies ? "chance the test fails" : "chance the test fails. Does not cost the clean opinion"}</small>
      </div>
      <div className="fix">
        {c.fixable ? (
          <>
            <label className="tick"><input type="checkbox" checked={fixed} onChange={onFix} /> Fix it now</label>
            <small>{c.fix}. Works from {day(c.works_from)}.</small>
            <label className="cost"><input type="number" min={0} step={1} value={cost} aria-label={`Engineering days for ${c.name}`} onChange={(e) => onCost(e.target.value)} /> days</label>
          </>
        ) : (
          <small>Nothing to fix: no failure is expected from now on. What is on record stays.</small>
        )}
      </div>
      {open && (
        <div className="records">
          <p><b>The rule:</b> {c.rule}</p>
          {c.records.length > 0 && (
            <div className="scroll">
              <table className="fails">
                <thead><tr><th>Record</th><th>Day</th><th>What</th><th>Why it fails</th><th /></tr></thead>
                <tbody>
                  {c.records.map((r) => (
                    <tr key={r.id}>
                      <td><b>{r.id}</b></td><td className="nowrap">{day(r.day)}</td><td>{r.what}</td>
                      <td>{r.reason}{late[r.id] && <strong className="still" role="status">{late[r.id]}</strong>}</td>
                      <td><button onClick={() => void tryLate(r.id)}>Add evidence dated today</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {c.failed > c.records.length && <p>The first {c.records.length} of {c.failed} are listed.</p>}
        </div>
      )}
    </div>
  );
}
