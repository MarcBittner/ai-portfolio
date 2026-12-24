import { useEffect, useRef, useState } from "react";
import { ask } from "./api";
import type { DeskProps } from "./App";
import type { WeakPoints } from "./types";
import { count } from "./view";

export function WeakScreen({ plan, use, fail }: DeskProps) {
  const [answer, setAnswer] = useState<WeakPoints | null>(null);
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);
  useEffect(() => { turn.current++; setAnswer(null); }, [plan]);
  const send = async () => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const r = await ask<WeakPoints>("weak-points", plan);
      if (mine === turn.current) setAnswer(r);
    } catch (e) { fail(e); } finally { setBusy(false); }
  };
  const best = answer?.best;
  return (
    <>
      <section>
        <h2>Who can we not afford to lose?</h2>
        <p>Takes each engineer off call for the whole plan, looks for the best rota the others can still make, and counts the client promises that break. Then it tries every cross-training to see which one removes most of that risk.</p>
        <button className="main" disabled={busy} onClick={send}>{busy ? "Testing every absence…" : "Test every absence"}</button>
      </section>
      {answer && answer.holesToday > 0 && <p className="errors">Even with everyone here, the present terms break {count(answer.holesToday, "promise")}. Those are counted in every row below.</p>}
      {answer && (best ? (
        <section className="note">
          <h2>Train {best.name} on {best.app}</h2>
          <p>{best.hours} hours. Added up over all the absences below, broken promises fall from {best.holesBefore} to {best.holesAfter}. That is the best of every single cross-training tried.</p>
          <button onClick={() => use(best.plan, `${best.name} is training on ${best.app}. ${best.hours} hours are booked against their limit.`)}>Book this training</button>
        </section>
      ) : <p className="ok-text">{answer.losses.some((l) => l.holes) ? "No single cross-training lowers these numbers." : "No client promise breaks if one person is gone."}</p>)}
      {answer && (
        <section>
          <h2>If this person is gone</h2>
          <div className="scroll">
            <table>
              <thead><tr><th>Engineer</th><th>Promises broken</th><th>Seats empty</th><th className="wide">What breaks</th></tr></thead>
              <tbody>{answer.losses.map((l) => (
                <tr key={l.name}>
                  <th scope="row">{l.name}</th><td className={l.holes ? "bad-text" : "ok-text"}>{l.holes}</td><td>{l.emptySeats}</td>
                  <td>{l.broken.length ? <ul className="small">{l.broken.map((b) => <li key={b}>{b}</li>)}</ul> : "Nothing. The others can cover."}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}
