import { showShort, show } from "./calendar";
import { type Plan, settledRoute } from "./engine";
import { CALL_NAME } from "./explain";
import type { Day, Project } from "./types";

interface Props {
  project: Project;
  plan: Plan;
  selected: string;
  onSelect: (name: string) => void;
}

export function Board({ project, plan, selected, onSelect }: Props) {
  const rows = project.parts.filter((x) => x.unknown);
  const from = project.today;
  const closes = rows.map((x) => plan.last.get(x.name)!.bothOpen);
  const to = Math.max(from + 28, ...closes.map((c) => c + 5), ...plan.tests.map((t) => t.end + 3));
  const at = (day: Day) => `${Math.min(100, Math.max(0, ((day - from) / (to - from)) * 100))}%`;
  const step = Math.max(1, Math.ceil((to - from) / 7 / 7)) * 7;
  const ticks: Day[] = [];
  for (let day = from; day < to; day += step) ticks.push(day);

  return (
    <section className="panel board" aria-labelledby="board-title">
      <h2 id="board-title">Ideas nobody has proven yet</h2>
      {!rows.length && <p>No part in this project has an open question.</p>}
      <ul className="legend" hidden={!rows.length}>
        <li><i className="k-window" /> both routes still open</li>
        <li><i className="k-test" /> test on the bench</li>
        <li><i className="k-close" /> a route closes</li>
      </ul>
      <div className="scroll" hidden={!rows.length}>
        <div className="gantt">
          <div className="g-head">
            <span>Part and call</span>
            <div className="axis">
              {ticks.map((t, i) => <span key={t} className={i % 2 ? "odd" : ""} style={{ left: at(t) }}>{showShort(t)}</span>)}
            </div>
          </div>
          {rows.map((x) => {
            const last = plan.last.get(x.name)!;
            const call = plan.calls.get(x.name);
            const test = plan.tests.find((t) => t.part === x.name);
            const late = last.bothOpen < from;
            const status = call ? CALL_NAME[call] : x.settled === "works" ? "Proven" : "Failed, on fallback";
            return (
              <button key={x.name} className="g-row" aria-pressed={selected === x.name} onClick={() => onSelect(x.name)}>
                <span className="g-name">
                  <small>{x.exhibit}</small>
                  <b>{x.name}</b>
                  <em className={`chip c-${call ?? x.settled}`}>{status}{x.lock ? ", yours" : ""}</em>
                </span>
                <span className="track">
                  {ticks.map((t) => <i key={t} className="tick" style={{ left: at(t) }} />)}
                  {!late && !x.settled && <i className="window" style={{ left: 0, width: at(last.bothOpen) }} />}
                  {test && (
                    <>
                      <i className="test" title={`${test.person}, ${show(test.start)} to ${show(test.end - 1)}`} style={{ left: at(test.start), width: `calc(${at(test.end)} - ${at(test.start)})` }} />
                      <span className="t-label" style={{ left: at(test.start) }}>{test.person}</span>
                    </>
                  )}
                  {!x.settled && <i className="close" title={`Last morning both routes can start: ${show(last.bothOpen)}`} style={{ left: at(last.bothOpen) }} />}
                  <span className={x.settled ? "note" : "c-label"} style={x.settled ? undefined : { left: at(last.bothOpen) }}>
                    {x.settled ? `Building: ${settledRoute(x).label}` : late ? `closed ${showShort(last.bothOpen)}` : showShort(last.bothOpen)}
                  </span>
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}
