import { useState, type CSSProperties } from "react";
import { DESK_NAME, waitText, type Cell, type Outcome } from "./model/plan";
import { num, weekOf } from "./model/words";
import type { Quarter } from "./model/types";

const LETTER: Record<string, string> = { build: "", science: "S", clinical: "C", privacy: "P", regulatory: "R", agency: "", release: "", wait: "" };

function say(q: Quarter, c: Cell | undefined, week: number): string {
  if (!c) return "";
  const name = (id: string) => q.launches.find((l) => l.id === id)!.name;
  if (c.step === "wait") return `Week ${week}: ${waitText({ on: c.on, weeks: 1, behind: c.behind }, name).replace("1 week ", "")}`;
  if (c.step === "build") return `Week ${week}: engineers build`;
  if (c.step === "agency") return `Week ${week}: with the agency`;
  if (c.step === "release") return `Week ${week}: release in stages`;
  return `Week ${week}: ${DESK_NAME[c.step]} review`;
}

export function Grid({ q, before, now, chosen, choose }: { q: Quarter; before: Outcome; now: Outcome; chosen: string; choose: (id: string) => void }) {
  const [hint, setHint] = useState("");
  const span = Math.min(60, q.weeks + 9);
  const weeks = Array.from({ length: span }, (_, i) => i + 1);
  return (
    <section aria-label="The quarter, week by week">
      <div className="scroll">
        <table className="grid" style={{ "--span": span } as CSSProperties}>
          <thead>
            <tr>
              <th className="name">Launch</th>
              <th>Ships</th>
              {weeks.map((w) => <th key={w} className={w === q.weeks ? "wk end" : "wk"}>{w}</th>)}
              <th className="worth">Members helped a month</th>
            </tr>
          </thead>
          <tbody>
            {now.rows.map((r, i) => {
              const l = q.launches[i];
              const was = before.rows[i].finish;
              return (
                <tr key={r.id} className={chosen === r.id ? "on" : ""}>
                  <th scope="row" className="name">
                    <button className="link" aria-pressed={chosen === r.id} onClick={() => choose(r.id)}>{l.name}</button>
                    <small>{l.team}{l.must && " · must ship"}{r.medical && " · medical wording"}</small>
                  </th>
                  <td className="ships">
                    <b className={r.stopped ? "off" : r.inQuarter ? "in" : "out"}>{r.stopped ? "Stopped" : r.finish === null ? "Never" : `Week ${r.finish}`}</b>
                    {was !== r.finish && <small>was {weekOf(was)}</small>}
                  </td>
                  {weeks.map((w) => {
                    const c = r.stopped ? undefined : r.cells[w - 1];
                    const text = say(q, c, w);
                    return (
                      <td key={w} className={w === q.weeks ? "wk end" : "wk"} title={text}
                        onMouseEnter={() => setHint(text && `${l.name}, ${text[0].toLowerCase()}${text.slice(1)}.`)}>
                        {c && <i className={`c ${DESK_NAME[c.step as keyof typeof DESK_NAME] ? "review" : c.step}`}>{LETTER[c.step]}</i>}
                      </td>
                    );
                  })}
                  <td className="worth">{l.reach === 0 ? "shared work" : r.worth === 0 ? <span className="off">no gain shown</span> : r.inQuarter ? num(r.worth) : <span className="off">0 of {num(r.worth)}</span>}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="legend">
        <span><i className="c build" /> build</span>
        <span><i className="c review">C</i> review: Science, Clinical, Privacy, Regulatory</span>
        <span><i className="c wait" /> waiting</span>
        <span><i className="c agency" /> at the agency</span>
        <span><i className="c release" /> staged release</span>
        <span>The thick line is the end of the quarter.</span>
        <span className="phone">The number at the right is members helped a month.</span>
      </p>
      <p className="hint" aria-live="polite">{hint || "Point at or tap a week to see who holds the work. Choose a launch by its name to see what would move it."}</p>
    </section>
  );
}
