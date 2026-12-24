import { useState } from "react";
import type { Apply, Kind, Measured, Plan, Shipped, Workspace } from "./types";
import { KIND_NAMES, num, weeks } from "./view";

const VERDICTS: Record<Measured["verdict"], string> = {
  worked: "It worked", hurt: "It did harm", unclear: "Too small to call", early: "Too early", unusable: "Cannot be measured",
};
const signed = (n: number) => (Math.round(n) > 0 ? "+" : Math.round(n) < 0 ? "−" : "") + num(Math.abs(n));

function Chart({ m }: { m: Measured }) {
  const [at, setAt] = useState<number>();
  const w = 560, h = 170, left = 56, right = 10, top = 12, bottom = 24;
  const all = m.line.flatMap((p) => [p.actual, p.normal]);
  const spread = Math.max(...all) - Math.min(...all) || 1;
  const low = Math.max(0, Math.min(...all) - spread * 0.15), high = Math.max(...all) + spread * 0.15;
  const x = (i: number) => left + (i * (w - left - right)) / Math.max(1, m.line.length - 1);
  const y = (v: number) => top + ((high - v) * (h - top - bottom)) / (high - low);
  const path = (key: "actual" | "normal") => m.line.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p[key]).toFixed(1)}`).join("");
  const change = m.line.findIndex((p) => p.after);
  const cut = change > 0 ? (x(change) + x(change - 1)) / 2 : 0;
  const p = at === undefined ? undefined : m.line[at];
  return (
    <figure>
      <figcaption>
        <span className="key actual" /> Changed pages <span className="key normal" /> What untouched pages predict
        <span className="tip">{p ? `Week ${at! + 1}: ${num(p.actual)} against ${num(p.normal)}` : "Non-branded clicks a week"}</span>
      </figcaption>
      <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label={`${m.title}: weekly clicks on the changed pages against what untouched pages predict`}
        onMouseLeave={() => setAt(undefined)}
        onMouseMove={(e) => {
          const box = e.currentTarget.getBoundingClientRect();
          const i = Math.round((((e.clientX - box.left) / box.width) * w - left) / ((w - left - right) / Math.max(1, m.line.length - 1)));
          setAt(Math.min(m.line.length - 1, Math.max(0, i)));
        }}>
        {[low + (high - low) * 0.1, (low + high) / 2, high - (high - low) * 0.1].map((v) => (
          <g key={v}><line className="grid" x1={left} x2={w - right} y1={y(v)} y2={y(v)} /><text x={left - 6} y={y(v) + 4} textAnchor="end">{num(v)}</text></g>
        ))}
        {cut > 0 && <><line className="cutline" x1={cut} x2={cut} y1={top} y2={h - bottom} /><text x={cut} y={h - 8} textAnchor="middle">released</text></>}
        <path className="normal" d={path("normal")} />
        <path className="actual" d={path("actual")} />
        {p && at !== undefined && <><line className="grid" x1={x(at)} x2={x(at)} y1={top} y2={h - bottom} />
          <circle className="actual" cx={x(at)} cy={y(p.actual)} r={4} /><circle className="normal" cx={x(at)} cy={y(p.normal)} r={4} /></>}
      </svg>
    </figure>
  );
}

const FIELDS: [keyof Shipped, string][] = [
  ["changed_before", "Changed pages, weeks before"], ["changed_after", "Changed pages, weeks after"],
  ["untouched_before", "Untouched pages, weeks before"], ["untouched_after", "Untouched pages, weeks after"],
  ["brand_before", "Branded clicks, weeks before"], ["brand_after", "Branded clicks, weeks after"],
];

function ResultForm({ start, save, cancel }: { start: Shipped; save: (r: Shipped) => Promise<boolean>; cancel: () => void }) {
  const [title, setTitle] = useState(start.title);
  const [kind, setKind] = useState<Kind>(start.kind);
  const [expected, setExpected] = useState(String(start.expected));
  const [text, setText] = useState<Record<string, string>>(Object.fromEntries(FIELDS.map(([k]) => [k, (start[k] as number[]).join(" ")])));
  const [error, setError] = useState("");
  return (
    <form className="fields" onSubmit={(e) => {
      e.preventDefault();
      try {
        const series = Object.fromEntries(FIELDS.map(([k]) => [k, weeks(text[k])]));
        setError("");
        void save({ ...start, title, kind, expected: Number(expected) || 0, ...series });
      } catch (err) {
        setError((err as Error).message);
      }
    }}>
      <label className="wide">What shipped<input required maxLength={160} value={title} onChange={(e) => setTitle(e.target.value)} /></label>
      <label>Kind of work<select value={kind} onChange={(e) => setKind(e.target.value as Kind)}>
        {(Object.keys(KIND_NAMES) as Kind[]).filter((k) => k !== "groundwork").map((k) => <option key={k} value={k}>{KIND_NAMES[k]}</option>)}</select></label>
      <label>Calculated gain a month, from the ticket<input type="number" min={0} max={1e9} step="any" required value={expected} onChange={(e) => setExpected(e.target.value)} /></label>
      {FIELDS.map(([k, label]) => <label key={k}>{label}<textarea rows={2} value={text[k]} onChange={(e) => setText({ ...text, [k]: e.target.value })} /></label>)}
      {error && <p className="error wide" role="alert">{error}</p>}
      <div className="row wide"><button>Measure it</button><button type="button" className="plain" onClick={cancel}>Cancel</button></div>
    </form>
  );
}

export function ResultsTab({ ws, plan, apply }: { ws: Workspace; plan: Plan; apply: Apply }) {
  const [editing, setEditing] = useState("");
  const put = (r: Shipped) => apply((w) => ({ ...w, results: w.results.some((x) => x.id === r.id) ? w.results.map((x) => (x.id === r.id ? r : x)) : [...w.results, r] }));
  const free = () => {
    let i = 1;
    while (ws.results.some((r) => r.id === `S-${i}`)) i++;
    return `S-${i}`;
  };
  return (
    <>
      <p className="lead">Clicks after a release rise and fall for reasons that are not the release. A video can send people to search
        for the brand, and the whole market can move. Each result is split into those parts before it counts.</p>
      <div className="results">
        {plan.results.map((m) => {
          const shipped = ws.results.find((r) => r.id === m.id)!;
          return (
            <section key={m.id} className="card">
              <span className={`pill v-${m.verdict}`}>{VERDICTS[m.verdict]}</span>
              <h2>{m.title}</h2>
              <p className="sub">{KIND_NAMES[m.kind]} · {m.note}</p>
              {m.line.length > 0 && <Chart m={m} />}
              {m.line.length > 0 && (
                <table>
                  <tbody>
                    <tr><td>All clicks, compared with before</td><td className="n">{signed(m.raw)}</td></tr>
                    <tr><td>Branded searches</td><td className="n">{shipped.brand_before.length ? signed(m.brand) : "not given"}</td></tr>
                    <tr><td>The market, seen on untouched pages</td><td className="n">{signed(m.market)}</td></tr>
                    <tr className="sum"><td>The work itself<small>swings under {num(m.margin)} are normal</small></td><td className="n">{signed(m.work)}</td></tr>
                    <tr><td>The work, per 4 weeks, against {num(m.expected)} calculated</td><td className="n">{signed(m.monthly)}</td></tr>
                  </tbody>
                </table>
              )}
              <div className="row">
                {shipped.counted
                  ? <button className="plain" onClick={() => void put({ ...shipped, counted: false })}>Stop counting this result</button>
                  : <button disabled={m.verdict === "early" || m.verdict === "unusable"} onClick={() => void put({ ...shipped, counted: true })}>Count this result</button>}
                <button className="link" onClick={() => setEditing(editing === m.id ? "" : m.id)}>{editing === m.id ? "Close the numbers" : "Edit the numbers"}</button>
                <button className="link" onClick={() => void apply((w) => ({ ...w, results: w.results.filter((r) => r.id !== m.id) }))}>Remove</button>
              </div>
              {editing === m.id && <ResultForm key={JSON.stringify(shipped)} start={shipped} cancel={() => setEditing("")} save={put} />}
            </section>
          );
        })}
        <section className="card">
          <h2>How much of a calculated gain to expect</h2>
          <p>Without results of your own the share is a starting guess. Each result you count moves its row, and the list is ranked
            again. Unclear results count too: leaving them out would flatter the rest.</p>
          <div className="scroll"><table>
            <thead><tr><th>Kind of work</th><th className="n">Expect</th><th className="n">Based on</th></tr></thead>
            <tbody>{(Object.keys(KIND_NAMES) as Kind[]).filter((k) => k !== "groundwork").map((k) => (
              <tr key={k}><td>{KIND_NAMES[k]}</td><td className="n"><b>{Math.round(plan.delivery[k] * 100)}%</b></td>
                <td className="n">{((n) => (n ? `${n} ${n === 1 ? "result" : "results"}` : "starting guess"))(plan.results.filter((r) => r.kind === k && r.counts).length)}</td></tr>
            ))}</tbody>
          </table></div>
          {editing === "new"
            ? <ResultForm start={{ id: free(), title: "", kind: "title", expected: 0, changed_before: [], changed_after: [], untouched_before: [], untouched_after: [], brand_before: [], brand_after: [], counted: false }}
              cancel={() => setEditing("")} save={async (r) => { const ok = await put(r); if (ok) setEditing(""); return ok; }} />
            : <button className="plain" disabled={ws.results.length >= 40} onClick={() => setEditing("new")}>Measure your own release</button>}
        </section>
      </div>
    </>
  );
}
