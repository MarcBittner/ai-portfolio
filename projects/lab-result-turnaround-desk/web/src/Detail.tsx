import { useState } from "react";
import { call, type Board, type Draft, type Result } from "./api";

interface Props {
  result: Result; who: string; board: Board;
  run: (work: () => Promise<unknown>) => Promise<void>;
  update: (r: Result) => void;
}

export function Detail({ result: r, who, board, run, update }: Props) {
  const [draft, setDraft] = useState<Draft>();
  const [text, setText] = useState("");
  const [phoned, setPhoned] = useState(false);
  const [busy, setBusy] = useState(false);
  const act = (path: string, body: object) => run(async () => update(await call<Result>(`results/${r.id}/${path}`, { who, ...body })));

  return (
    <section className="panel detail">
      <h2>{r.patient ?? `Unmatched result (${r.mrn})`}: {r.panel}</h2>
      <p>Record {r.mrn}, born {r.dob} on the lab report. <b>{r.status}</b>.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Marker</th><th>Value</th><th>Lab range</th><th>Clinic range</th><th>Finding</th></tr></thead>
          <tbody>
            {r.markers.map((m) => (
              <tr key={m.marker}>
                <td>{m.marker}</td><td>{m.value} {m.unit}</td>
                <td>{m.lab[0]} to {m.lab[1]}</td><td>{m.clinic[0]} to {m.clinic[1]}</td>
                <td><span className={`badge ${m.level.replace(/ /g, "-")}`}>{m.level}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {r.status === "held" && (
        <div>
          <p>The birth date on this report does not match the chart with that record number, so nothing was filed. Check with the lab, then file it by hand.</p>
          {board.patients.filter((p) => p.mrn === r.mrn).map((p) => (
            <button key={p.id} onClick={() => act("match", { patient_id: p.id })}>File to {p.name}, born {p.dob}</button>
          ))}
        </div>
      )}
      {r.status === "needs sign-off" && <button onClick={() => act("sign", {})}>Sign off result</button>}
      {r.status === "ready to tell" && (
        <div>
          <p>Signed off by {r.signed_by}.</p>
          <button disabled={busy} onClick={async () => {
            setBusy(true);
            await run(async () => {
              const d = await call<Draft>(`results/${r.id}/draft`, { who });
              setDraft(d); setText(d.text);
            });
            setBusy(false);
          }}>{busy ? "Drafting…" : "Draft message with AI"}</button>
          {draft && (
            <>
              <p><small>Written by: {draft.source}. Check: {draft.checked}.</small></p>
              <textarea aria-label="Message to patient" rows={7} value={text} onChange={(e) => setText(e.target.value)} />
              <details><summary>What the model was sent (no name, birth date or record number)</summary><pre>{draft.sent_to_model}</pre></details>
              {r.level === "critical" && (
                <label className="check"><input type="checkbox" checked={phoned} onChange={(e) => setPhoned(e.target.checked)} /> I have phoned the patient about the critical value</label>
              )}
              <button onClick={() => act("send", { message: text, phoned })}>Send to patient</button>
            </>
          )}
        </div>
      )}
      {r.status === "patient told" && (
        <div role="status"><p>Sent by {r.told_by}. The numbers at the top now include this result.</p><pre>{r.message}</pre></div>
      )}
    </section>
  );
}
