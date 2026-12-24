import { useEffect, useRef, useState } from "react";
import { sheetIn, sheetOut } from "./api";
import { Num } from "./Num";
import type { Portfolio, Role } from "./types";
import { WEEKS } from "./view";

const ROLES: Record<Role, string> = { data_engineer: "Data engineers", ai_engineer: "AI engineers", analyst: "Clinical analysts", privacy: "Privacy reviewers" };
const GUESSES: [keyof Portfolio["assumptions"], string, number][] = [
  ["own_model_ai_weeks", "AI engineer weeks to run a model in our own cloud", 60],
  ["own_model_data_weeks", "Data engineer weeks to run a model in our own cloud", 60],
  ["review_analyst_weeks", "Clinical analyst weeks to add a person's review", 60],
  ["rules_value_lost", "Value lost when rules replace a trained model, %", 100]];

export function Data({ portfolio, busy, onChange, onDone }: {
  portfolio: Portfolio; busy: boolean; onChange: (p: Portfolio) => Promise<boolean>; onDone: () => void;
}) {
  const [csv, setCsv] = useState("");
  const [problem, setProblem] = useState("");
  const [away, setAway] = useState({ role: "data_engineer" as Role, from_week: 1, to_week: 2, people: 1, why: "" });
  // Rows the reader has pasted but not planned yet are never written over by a change made elsewhere.
  const typed = useRef(false);
  const sheet = async () => {
    try {
      const r = await sheetOut(portfolio);
      if (!typed.current) setCsv(r.csv);
    } catch (e) {
      setProblem((e as Error).message);
    }
  };
  useEffect(() => { sheet(); }, [portfolio]);
  const [start, setStart] = useState(portfolio.start);
  useEffect(() => setStart(portfolio.start), [portfolio.start]);

  const load = async () => {
    setProblem("");
    if (csv.length > 100_000) return setProblem("The sheet is too long. The limit is 100,000 characters.");
    try {
      const next = await sheetIn(portfolio, csv);
      typed.current = false;
      if (await onChange(next)) onDone();
    } catch (e) {
      setProblem((e as Error).message);
    }
  };
  const save = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(portfolio, null, 2)], { type: "application/json" }));
    a.download = "ai-quarter-plan.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const open = async (file: File | undefined) => {
    if (!file) return;
    setProblem("");
    try {
      const plan = JSON.parse(await file.text());
      if (!["works", "agreements", "tables"].every((k) => Array.isArray(plan?.[k])) || !plan.team) throw new Error();
      if (await onChange(plan)) onDone();
    } catch {
      setProblem("That file is not a saved plan.");
    }
  };

  return (
    <section>
      <h1>Your numbers</h1>
      <div className="panel">
        <h2>The work list</h2>
        <p>Paste rows from a spreadsheet, with the column names in the first row. Separate tables with a semicolon, and write
          (optional 10%) after a table the work can do without. Up to 12 rows.</p>
        <textarea className="mono" rows={14} wrap="off" aria-label="Work list" value={csv} onChange={(e) => { typed.current = true; setCsv(e.target.value); }} />
        {problem && <div className="error" role="alert">{problem.split("\n").map((l) => <div key={l}>{l}</div>)}</div>}
        <div className="row"><button className="main" onClick={load} disabled={busy}>Plan this list</button>
          <button onClick={() => { typed.current = false; setProblem(""); sheet(); }}>Show the planned list again</button></div>
        <p className="small">Tables you can name: {portfolio.tables.map((t) => t.name).join("; ")}.
          Methods: train, prompt, rules. Hosts: own, vendor_us, vendor_abroad.</p>
      </div>
      <div className="two">
        <div className="panel">
          <h2>Team</h2>
          <div className="scroll"><table className="terms team"><thead><tr><th>Role</th><th>People</th><th>Of these, running the platform</th></tr></thead>
            <tbody>{(Object.keys(ROLES) as Role[]).map((r) => {
              const s = portfolio.team[r] ?? { people: 0, run: 0 };
              const set = (part: Partial<typeof s>) => onChange({ ...portfolio, team: { ...portfolio.team, [r]: { ...s, ...part } } });
              return <tr key={r}><th scope="row">{ROLES[r]}</th>
                <td><Num label={`${ROLES[r]}, people`} value={s.people} max={50} step={0.5} onChange={(people) => set({ people })} /></td>
                <td><Num label={`${ROLES[r]}, running the platform`} value={s.run} max={50} step={0.5} onChange={(run) => set({ run })} /></td></tr>;
            })}</tbody></table></div>
          <h3>Time away</h3>
          {portfolio.away.map((a, i) => <p key={i}>{a.people} of the {ROLES[a.role].toLowerCase()}, weeks {a.from_week} to {a.to_week}{a.why && `: ${a.why}`}{" "}
            <button disabled={busy} onClick={() => onChange({ ...portfolio, away: portfolio.away.filter((_, n) => n !== i) })}>Remove</button></p>)}
          <div className="row">
            <select aria-label="Role away" value={away.role} onChange={(e) => setAway({ ...away, role: e.target.value as Role })}>
              {Object.entries(ROLES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
            <label>people <Num label="People away" value={away.people} min={0.5} max={50} step={0.5} onChange={(people) => setAway({ ...away, people })} /></label>
            <label>from week <Num label="Away from week" value={away.from_week} min={1} max={WEEKS} onChange={(from_week) => setAway({ ...away, from_week })} /></label>
            <label>to <Num label="Away to week" value={away.to_week} min={1} max={WEEKS} onChange={(to_week) => setAway({ ...away, to_week })} /></label>
            <button disabled={busy || away.to_week < away.from_week || portfolio.away.length >= 20}
              onClick={() => onChange({ ...portfolio, away: [...portfolio.away, away] })}>Add time away</button>
          </div>
        </div>
        <div className="panel">
          <h2>Planning guesses</h2>
          <p className="small">These figures price the ways out. They are your judgement, not facts the planner knows.</p>
          <div className="form">
            {GUESSES.map(([k, label, max]) => <label key={k}>{label}
              <Num label={label} value={portfolio.assumptions[k]} max={max} step={k === "rules_value_lost" ? 1 : 0.5}
                onChange={(n) => onChange({ ...portfolio, assumptions: { ...portfolio.assumptions, [k]: n } })} /></label>)}
            <label>First Monday of the quarter <input type="date" value={start}
              onChange={(e) => setStart(e.target.value)}
              onBlur={() => start && start !== portfolio.start ? onChange({ ...portfolio, start }).then((ok) => { if (!ok) setStart(portfolio.start); })
                : setStart(portfolio.start)} /></label>
          </div>
          <h3>Whole plan as a file</h3>
          <p className="small">Agreements, tables, team and work. Tables and what they are built from are changed in this file.</p>
          <div className="row"><button onClick={save}>Save to a file</button>
            <label>Open a saved file <input type="file" accept=".json,application/json"
              onChange={(e) => { open(e.target.files?.[0]); e.target.value = ""; }} /></label></div>
        </div>
      </div>
    </section>
  );
}
