import type { Side, Trace } from "./api";

const clean = (sql: string) => sql.replace(/--[^\n]*/g, "").replace(/\s+/g, " ").trim();
const show = (v: string | number | null) => (v === null ? "unreadable" : v);

function Cells({ now, before }: { now: Side; before?: Side }) {
  return (
    <>
      {(["entries", "balance", "announced"] as const).map((k) => (
        <td key={k} className={before && before[k] !== now[k] ? "num moved" : "num"}>{show(now[k])}</td>
      ))}
    </>
  );
}

export function TraceView({ trace }: { trace: Trace }) {
  const both = trace.steps.some((s) => s.who.startsWith("Tarnbrook"));
  return (
    <div className="scroll">
      <table className="trace">
        <thead>
          <tr>
            <th rowSpan={2}>#</th><th rowSpan={2}>Who</th><th rowSpan={2}>What happened</th>
            <th colSpan={3} className="group">Quillhaven Credit Union</th>
            {both && <th colSpan={3} className="group">Tarnbrook Savings</th>}
          </tr>
          <tr>
            <th className="num">Entries</th><th className="num">Balance</th><th className="num">Announced</th>
            {both && <><th className="num">Entries</th><th className="num">Balance</th><th className="num">Announced</th></>}
          </tr>
        </thead>
        <tbody>
          {trace.steps.map((s, i) => (
            <tr key={i} className={s.kind}>
              <td>{i + 1}</td>
              <td>{s.who}</td>
              <td>
                <b>{s.what}</b>{s.uncommitted && <em> not committed yet</em>}
                {s.sql.includes(" ") && <code>{clean(s.sql)}</code>}
              </td>
              <Cells now={s.state.A} before={trace.steps[i - 1]?.state.A} />
              {both && <Cells now={s.state.B} before={trace.steps[i - 1]?.state.B} />}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
