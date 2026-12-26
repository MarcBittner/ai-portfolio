import { useState } from "react";
import type { Proof, Question } from "./api";
import { plural, sorted } from "./view";

const STATE = { settled: "Settled by the powder", open: "Ask the pharmacist", answered: "Answered by the pharmacist", "not seen": "Not seen in the past orders" };

export function RuleTable({ proof, change }: { proof: Proof; change: (id: string, value: string) => void }) {
  return (
    <div className="rules">
      {proof.rules.map((r) => {
        const clash = r.state !== "not seen" && !r.standing.includes(r.selected);
        return (
          <fieldset key={r.id} className={clash || r.against > 1 ? "clash" : r.state.replace(" ", "")}>
            <legend>{r.title}</legend>
            <span className="state">{clash ? "The powder says otherwise" : r.against > 1 ? `The answer goes against ${plural(r.against, "past order")}` : STATE[r.state]}</span>
            {r.options.map((o) => (
              <label key={o.value}>
                <input type="radio" name={r.id} checked={r.selected === o.value} onChange={() => change(r.id, o.value)} />
                <span>{o.label}</span>
                <span className="bar" aria-hidden="true"><i style={{ width: `${(o.fits / proof.compared) * 100}%` }} /></span>
                <b>{o.fits} of {proof.compared}</b>
              </label>))}
          </fieldset>);
      })}
    </div>);
}

const LABEL: Record<string, string> = { wrong: "Wrong", same: "Same tablet", unexplained: "Unexplained", held: "Held", "set aside": "Set aside", "not compared": "Not compared" };

export function Orders({ proof }: { proof: Proof }) {
  const [all, setAll] = useState(false);
  const rows = sorted(proof.orders);
  const shown = all ? rows : rows.slice(0, 6);
  return (
    <section>
      <h2>1. Past orders, worst first</h2>
      <p>"Made" is worked out from the powder on the signed worksheet, corrected for extra powder, lot potency and dilution.</p>
      <div className="scroll">
        <table className="orders">
          <thead><tr><th>Order</th><th>The system says</th><th>Connector would print</th><th>Pharmacy made</th><th>Result</th></tr></thead>
          <tbody>
            {shown.map((o, i) => (
              <tr key={o.rx + i} className={o.status.replace(" ", "")}>
                <td data-l="Order"><b>{o.rx}</b><small>{o.drug}</small></td>
                <td data-l="System says">{o.said}</td>
                <td data-l="Would print">{o.would || "–"}</td>
                <td data-l="Made">{o.made || "–"}</td>
                <td data-l="Result"><b>{LABEL[o.status] ?? o.status}</b><small>{o.why}</small></td>
              </tr>))}
          </tbody>
        </table>
      </div>
      {rows.length > 6 && <button onClick={() => setAll(!all)}>{all ? "Show the first 6" : `Show all ${rows.length} orders`}</button>}
    </section>);
}

export function Questions({ proof, answer, copy }: { proof: Proof; answer: (o: Question["options"][number]) => void; copy: (t: string) => void }) {
  const text = proof.questions.map((q, i) => `${i + 1}. ${q.text}\n   ${q.options.map((o) => `[ ] ${o.label}`).join("   ")}\n   Why we ask: ${q.why}`).join("\n\n");
  return (
    <section>
      <h2>3. Ask the pharmacist before you leave</h2>
      <p>The past orders cannot answer {proof.questions.length === 1 ? "this" : "these"}. Press what the pharmacist says.</p>
      <ol className="questions">
        {proof.questions.map((q) => (
          <li key={q.id}>
            <b>{q.text}</b>
            <p>{q.why}</p>
            {q.options.map((o) => <button key={o.label} onClick={() => answer(o)}>{o.label}</button>)}
          </li>))}
      </ol>
      <button className="link" onClick={() => copy(text)}>Copy the questions</button>
    </section>);
}
