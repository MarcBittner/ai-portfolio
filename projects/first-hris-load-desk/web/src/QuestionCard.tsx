import { useState } from "react";
import type { TabProps } from "./App";
import { answer, hold } from "./core/desk";
import { money, showDate } from "./core/dates";
import { ROLE_NAME, SRC_NAME, WORKS_HERE } from "./core/policy";
import type { Question } from "./core/types";
import { Tag } from "./ui";

export function QuestionCard({ q, desk, state, change, open, toggle, advice }: TabProps & { q: Question; open: boolean; toggle: () => void; advice: "ask" | "hold" | "later" }) {
  const [own, setOwn] = useState("");
  const people = desk.roster.people.filter((p) => q.people.includes(p.key));
  const recs = people.flatMap((p) => p.recs);
  const single = people.length === 1 && q.kind !== "SAME" && q.kind !== "DIVISION" && !people[0].open.some((k) => WORKS_HERE.has(k.split("|")[0])) ? people[0] : undefined;
  return (
    <article className={`q ${open ? "open" : ""}`}>
      <button className="qhead" aria-expanded={open} onClick={toggle}>
        <span className="qt"><b>{q.title}</b><span className="small muted">{q.divisions.join(" and ") || "No division"}. {ROLE_NAME[q.role]}, {q.minutes} min.{q.atRisk ? ` ${money(q.atRisk)} a fortnight in doubt.` : ""}</span></span>
        <span className="tags">{q.reopened && <Tag kind="warn">Open again</Tag>}<Tag kind={advice === "ask" ? "can" : advice === "hold" ? "warn" : "next"}>{advice === "ask" ? "Ask now" : advice === "hold" ? "Hold out" : "Can wait"}</Tag></span>
      </button>
      {open && (
        <div className="qbody">
          {q.reopened && <p className="alert">You answered "{q.reopened.was}". {q.reopened.changes.length ? `Since then the export changed. ${q.reopened.changes.join(". ")}.` : "That answer no longer fits."} That answer is not used any more.</p>}
          <p>{q.why}</p>
          <div className="scroll">
            <table className="ev">
              <thead><tr><th>System</th><th>Number</th><th>Name</th><th>Division</th><th>Type</th><th>Start</th><th>End or last seen</th><th>Pay</th><th>Email</th></tr></thead>
              <tbody>
                {recs.map((r) => (
                  <tr key={r.id}><th scope="row">{SRC_NAME[r.src]}</th><td>{r.no}</td><td>{r.name.given} {r.name.surname}</td><td>{r.division ?? "none"}</td><td>{r.type ?? (r.src === "logins" ? (r.enabled ? "Login on" : "Login off") : "none")}</td>
                    <td>{r.start ? showDate(r.start) : ""}</td><td>{r.src === "ledger" ? `last invoice ${showDate(r.last)}` : r.src === "logins" ? `last sign-in ${showDate(r.last)}` : r.end ? showDate(r.end) : ""}</td>
                    <td>{r.annual !== undefined ? `${money(r.annual)}${r.fte && r.fte !== 1 ? `, ${Math.round(r.fte * 100)}%` : ""}` : r.dayRate ? `${money(r.dayRate)} a day` : ""}</td><td>{r.emails.join(" ")}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="opts">
            {q.options.map((o) => <button key={o.id} className="opt" onClick={() => change((s) => answer(s, q.key, o.id))}><b>{o.label}</b><span className="small">{o.effect}</span></button>)}
            {q.input && (
              <form className="opt" onSubmit={(e) => { e.preventDefault(); change((s) => answer(s, q.key, "own", own.trim().replace(/[$,]/g, ""))); }}>
                <label htmlFor={`own-${q.key}`}><b>{q.input.label}</b></label>
                <span className="row"><input id={`own-${q.key}`} type={q.input.kind === "date" ? "date" : "text"} inputMode={q.input.kind === "money" ? "decimal" : undefined} value={own} onChange={(e) => setOwn(e.target.value)} /><button disabled={!own.trim()}>Use this</button></span>
              </form>
            )}
            {single && <button className="opt quiet" onClick={() => change((s) => hold(s, single.key))}><b>Hold out of this load</b><span className="small">Do not ask now. Payroll pays {single.name} by hand this run, which takes {state.policy.holdMinutes} minutes.</span></button>}
          </div>
          <p className="small muted">An answer uses {q.minutes} minutes of the {ROLE_NAME[q.role].toLowerCase()}'s time.</p>
        </div>
      )}
    </article>
  );
}
