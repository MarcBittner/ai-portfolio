import { useState } from "react";
import { Refused, call } from "./api";
import type { Answer, Answers, Reading, Status, Use, Workbook } from "./types";
import { looser } from "./view";

const STATUS: Record<Status, string> = {
  allowed: "Allowed", approval: "Needs written approval", not_mentioned: "Not mentioned", prohibited: "Forbidden",
};
interface Props {
  wb: Workbook; uses: Record<Use, string>; start: string;
  use: (next: Workbook) => Promise<void>; add: (next: Workbook) => Promise<boolean>;
}

export default function Agreements({ wb, uses, start, use, add }: Props) {
  const first = wb.agreements.find((a) => a.id === start) ?? wb.agreements.find((a) => a.unread) ?? wb.agreements[0];
  const [id, setId] = useState(first?.id ?? "");
  const [text, setText] = useState(first?.text ?? "");
  const [reading, setReading] = useState<Reading | null>(null);
  const [mine, setMine] = useState<Answers>(first?.answers ?? {});
  const [state, setState] = useState("");
  const [name, setName] = useState("");
  const deal = wb.agreements.find((a) => a.id === id);

  const pick = (next: string, from = wb) => {
    const a = from.agreements.find((x) => x.id === next);
    setId(next); setText(a?.text ?? ""); setMine(a?.answers ?? {}); setReading(null); setState("");
  };
  const read = async () => {
    setState("Reading...");
    try {
      const r = await call<Reading>("/api/agreements/read", { text });
      setReading(r); setMine(r.answers); setState("");
    } catch (e) {
      setState(e instanceof Refused ? e.errors.join(" ") : String(e));
    }
  };
  const set = (u: Use, patch: Partial<Answer>) =>
    setMine((m) => ({ ...m, [u]: { ...(m[u] ?? { status: "not_mentioned", weeks: 0, clause: "" }), ...patch } }));
  const save = () => {
    const answers = Object.fromEntries((Object.keys(uses) as Use[]).filter((u) => mine[u])
      .map((u) => [u, { status: mine[u]!.status, weeks: mine[u]!.weeks, clause: mine[u]!.clause, reason: mine[u]!.reason ?? "" }]));
    void use({ ...wb, agreements: wb.agreements.map((a) => (a.id === id ? { ...a, text, answers, unread: false } : a)) });
  };
  const create = async () => {
    const label = name.trim();
    if (!label || wb.agreements.some((a) => a.name.toLowerCase() === label.toLowerCase())) { setState("Give the agreement a new name."); return; }
    const next = { ...wb, agreements: [...wb.agreements, { id: label.slice(0, 60), name: label, text: "", unread: false, answers: {} }] };
    if (await add(next)) { setName(""); pick(label.slice(0, 60), next); }
  };

  return (
    <section className="panel">
      <h2>What each data use agreement lets the team do</h2>
      <div className="row">
        <label>Agreement
          <select value={id} onChange={(e) => pick(e.target.value)}>
            {wb.agreements.map((a) => <option key={a.id} value={a.id}>{a.name}{a.unread ? " (new version, unread)" : ""}</option>)}
          </select></label>
        <label>New agreement name<input className="wide" value={name} maxLength={60} onChange={(e) => setName(e.target.value)} /></label>
        <button className="quiet" onClick={() => void create()}>Add agreement</button>
      </div>
      {deal && <>
        {deal.unread && !reading && <p className="moved">This is a new version. The plan still rests on the old one. Read it, check the answers, then use them.</p>}
        <p className="soft">Used by: {wb.requests.filter((r) => r.data.some((d) => d.agreement === id)).map((r) => r.name).join(", ") || "no request yet. Name it in the data column under Your data."}</p>
        <label>Agreement text (paste your own over it)
          <textarea rows={12} value={text} maxLength={20000} onChange={(e) => { setText(e.target.value); setReading(null); }} /></label>
        <div className="row"><button onClick={() => void read()} disabled={state === "Reading..." || text.trim().length < 20}>Read the agreement</button>
          <span role="status">{state}</span></div>
        {reading && <p><span className={`badge ${reading.source === "model" ? "firm" : ""}`}>{reading.source === "model" ? `Read by a model: ${reading.label}` : "Read by word rules, no model"}</span> {reading.note}</p>}
        <div className="scroll"><table>
          <thead><tr><th>May the team...</th><th>Answer</th><th>Weeks to wait</th><th>Clause</th></tr></thead>
          <tbody>{(Object.keys(uses) as Use[]).map((u) => {
            const a = mine[u] ?? { status: "not_mentioned" as Status, weeks: 0, clause: "" };
            const read = reading?.answers[u];
            return (
              <tr key={u}>
                <td><strong>{uses[u]}</strong></td>
                <td><select aria-label={`Answer: ${uses[u]}`} value={a.status} disabled={!reading} onChange={(e) => set(u, { status: e.target.value as Status })}>
                  {(Object.keys(STATUS) as Status[]).map((s) => <option key={s} value={s}>{STATUS[s]}</option>)}</select></td>
                <td>{a.status === "approval" ? <input type="number" min={0} max={52} disabled={!reading} aria-label={`Weeks to wait: ${uses[u]}`} value={a.weeks}
                  onChange={(e) => set(u, { weeks: Math.max(0, Math.min(52, Math.round(Number(e.target.value)) || 0)) })} />
                  : a.status === "not_mentioned" ? `${wb.settings.amendment_weeks}, for an amendment` : "none"}
                  {a.status === "approval" && a.weeks === 0 && <small>no time limit stated: {wb.settings.amendment_weeks} weeks planned</small>}</td>
                <td className="clause">{a.clause || "No clause mentions this."}{read?.check && <small>{read.check}</small>}
                  {read && looser(a.status, read.status) && <label>Why is this looser than the agreement reads? (15 characters or more)
                    <input className="wide" value={a.reason ?? ""} maxLength={300} onChange={(e) => set(u, { reason: e.target.value })} /></label>}</td>
              </tr>
            );
          })}</tbody>
        </table></div>
        <div className="row"><button onClick={save} disabled={!reading}>Use these answers in the plan</button>
          {!reading && <span className="soft">Read the agreement first.</span>}</div>
      </>}
    </section>
  );
}
