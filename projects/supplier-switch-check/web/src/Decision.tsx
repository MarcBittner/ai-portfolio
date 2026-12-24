import { useState } from "react";
import { call, type Decision, type Run } from "./api";

const CHOICES = [["matching", "Switch for those who match"], ["everyone", "Switch everyone"], ["nobody", "Do not switch"]] as const;

export function DecisionPanel({ run }: { run: Run }) {
  const [made, setMade] = useState<Decision | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const choose = (choice: string) => call<Decision>(`/api/runs/${run.id}/decision`, { choice }).then((d) => { setMade(d); setProblem(null); }).catch((e: Error) => { setMade(null); setProblem(e.message); });
  const download = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(made, null, 2)], { type: "application/json" }));
    Object.assign(document.createElement("a"), { href: url, download: "switch-list.json" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <section id="decide" className="panel">
      <h2>Decide</h2>
      <div className="row">{CHOICES.map(([id, text]) => <button key={id} className={id === "matching" ? "" : "quiet"} onClick={() => void choose(id)}>{text}</button>)}</div>
      {problem && <p role="alert">{problem}.</p>}
      {made && (
        <>
          <p role="status"><strong>{made.counts.switch} people move to the new supplier, {made.counts.stay} stay with the current one.</strong></p>
          <p className="note">Importer version {made.importer.version}, rules <code>{made.importer.rules_hash.slice(0, 12)}</code>. Definition {made.definition.version}, <code>{made.definition.hash.slice(0, 12)}</code>.</p>
          <button className="quiet" onClick={download}>Download the list</button>
          {([["Stay with the current supplier", made.stay_with_current_supplier], ["Move to the new supplier", made.switch]] as const).map(([title, list]) => list.length > 0 && (
            <details key={title} open={title.startsWith("Stay") && list.length < 60}>
              <summary>{title}: {list.length}</summary>
              <div className="scroll"><table><thead><tr><th>Person</th><th>Reason</th></tr></thead><tbody>{list.map((p) => <tr key={p.person}><td>{p.person}</td><td>{p.reason}</td></tr>)}</tbody></table></div>
            </details>
          ))}
        </>
      )}
    </section>
  );
}
