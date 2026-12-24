import { useState } from "react";
import type { Act } from "./App";
import type { Change, State } from "./api";
import { type Group, group, ready, split, summary } from "./view";

const GROUPS: [Group, string, string][] = [
  ["stuck", "Stuck", "The agent stopped here on purpose."],
  ["alone", "The agent saves these alone", "Clear in the call, and this kind of change was right often enough."],
  ["ask", "Waits for you", "Each one says why."],
  ["refused", "Refused by the checks", "The agent cannot save these."],
  ["done", "Dealt with", ""],
];
type Props = { s: State; act: Act; busy: string };

export function CallTab({ s, act, busy }: Props) {
  const [own, setOwn] = useState(false);
  const [lose, setLose] = useState(false);
  const id = s.call.id;
  const stuck = s.changes.some((c) => c.state === "unknown");
  const count = s.changes.filter(ready).length;
  const mark = new Map(s.changes.filter((c) => c.line !== null).map((c) => [c.line, c]));

  const save = async () => {
    await act("save", "/api/save", { call_id: id, lose_answer: lose && !stuck });
    setLose(false);
  };

  return (
    <>
      <div className="calls">
        {s.calls.map((c) => (
          <button key={c.id} className="call" aria-pressed={!own && c.id === id} disabled={!!busy}
            onClick={() => { setOwn(false); void act("load", `/api/state?call=${c.id}`); }}>{c.title}</button>
        ))}
        <button className="call own" aria-pressed={own} onClick={() => setOwn(!own)}>Use your own call</button>
      </div>
      {own ? <OwnCall s={s} act={act} busy={busy} done={() => setOwn(false)} /> : (
        <div className="desk">
          <section className="changes">
            <h2>{summary(s.changes)}</h2>
            <p className="reader">
              {s.reader.kind === "model" ? <>Read by the language model <b>{s.reader.name}</b>.</> : <>Read by <b>plain rules</b>, not by a language model.</>}
              {s.reader.note && <> {s.reader.note}, so the rules took over.</>}
            </p>
            <div className="bar">
              <button className="main" disabled={!!busy || !count} onClick={() => void save()}>
                {busy === "save" ? "Saving…" : stuck ? "Finish the save" : `Save to CRM${count ? ` (${count})` : ""}`}
              </button>
              <button disabled={!!busy} onClick={() => void act("run", "/api/run", { call_id: id, use_model: s.model })}>
                {busy === "run" ? "Reading the call…" : s.model ? "Run the agent with the model" : "Run the agent again"}
              </button>
              {s.model && s.reader.kind === "model" && (
                <button className="quiet" disabled={!!busy} onClick={() => void act("run", "/api/run", { call_id: id, use_model: false })}>Read with plain rules</button>
              )}
              {!stuck && count > 0 && (
                <label className="check"><input type="checkbox" checked={lose} onChange={(e) => setLose(e.target.checked)} /> Lose the CRM's answer once</label>
              )}
            </div>
            {GROUPS.map(([g, name, hint]) => {
              const rows = s.changes.filter((c) => group(c) === g);
              return rows.length ? (
                <div key={g} className={`group ${g}`}>
                  <h3>{name} <span>{rows.length}</span></h3>
                  {hint && <p className="hint">{hint}</p>}
                  {rows.map((c) => <Row key={`${c.id}${c.state}`} c={c} act={act} busy={busy} />)}
                </div>
              ) : null;
            })}
          </section>
          <div className="side">
            <section>
              <h2>The call</h2>
              <p className="hint">{s.call.title}, {s.call.date}. Marked words are the agent's quotes.</p>
              <ol className="talk">
                {s.call.lines.map((l, i) => {
                  const c = mark.get(i);
                  const [a, q, b] = c ? split(l.text, c.quote) : [l.text, "", ""];
                  return (
                    <li key={i} className={l.side}>
                      <b>{l.speaker}</b> {a}{q && <mark className={group(c!)}>{q}</mark>}{b}
                    </li>
                  );
                })}
              </ol>
              <details>
                <summary>What the model is sent</summary>
                <p className="hint">Only the call. E-mail addresses and phone numbers are masked. Nothing from the CRM.</p>
                <pre>{s.sent}</pre>
              </details>
            </section>
            <Record s={s} act={act} busy={busy} />
          </div>
        </div>
      )}
    </>
  );
}

const DONE: Partial<Record<Change["state"], string>> = { saved: "Saved", undone: "Taken back", rejected: "Rejected", same: "Already in the CRM" };

function Row({ c, act, busy }: { c: Change; act: Act; busy: string }) {
  const [edit, setEdit] = useState(false);
  const [value, setValue] = useState(c.value);
  const [title, setTitle] = useState(c.title);
  const g = group(c);
  const decide = (action: string, v = "", t = "") => void act("decide", `/api/changes/${c.id}/decide`, { action, value: v, title: t });
  const date = c.field === "task" || c.field === "close_date";
  return (
    <article>
      <div className="what">
        <b>{c.label}</b>
        {c.field === "task" ? <span>{c.title}, due <strong>{c.shown}</strong></span>
          : <span><s>{c.before}</s> → <strong>{c.shown}</strong></span>}
        {DONE[c.state] && <em>{DONE[c.state]}{c.state === "saved" && (c.who === "Agent" ? " by the agent alone" : ", approved by you")}</em>}
        {c.state === "approved" && <em>Approved by you, not saved yet</em>}
      </div>
      {c.quote ? <q>{c.quote}</q> : <span className="hint">Your own value. Nobody said it in the call.</span>}
      {c.note && <p className="note">{c.note}</p>}
      {(g === "alone" || g === "refused" || (g === "ask" && c.state !== "approved")) && <ul>{c.why.map((w) => <li key={w}>{w}</li>)}</ul>}
      {g === "ask" && !edit && (
        <div className="bar">
          {c.others.map((o) => <button key={o.value} disabled={!!busy} onClick={() => decide("approve", o.value)}>Use {o.shown}</button>)}
          {c.state !== "approved" && <button disabled={!!busy} onClick={() => decide("approve")}>Approve {c.field === "task" ? "task" : c.shown}</button>}
          <button className="quiet" disabled={!!busy} onClick={() => setEdit(true)}>Edit</button>
          <button className="quiet" disabled={!!busy} onClick={() => decide("reject")}>Reject</button>
        </div>
      )}
      {g === "ask" && edit && (
        <form className="bar" onSubmit={(e) => { e.preventDefault(); decide("approve", value, title); }}>
          {c.field === "task" && <input aria-label="Task" maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />}
          <input aria-label={c.label} type={date ? "date" : "text"} required maxLength={60} value={value} onChange={(e) => setValue(e.target.value)} />
          <button disabled={!!busy}>Approve this</button>
          <button type="button" className="quiet" onClick={() => setEdit(false)}>Cancel</button>
        </form>
      )}
      {c.state === "conflict" && (
        <div className="bar">
          <button disabled={!!busy} onClick={() => decide("reject")}>Keep the CRM's value</button>
          <button className="quiet" disabled={!!busy} onClick={() => decide("approve")}>Approve {c.shown} anyway</button>
        </div>
      )}
      {c.state === "saved" && <button className="quiet" disabled={!!busy} onClick={() => void act("undo", `/api/changes/${c.id}/undo`, {})}>Undo</button>}
    </article>
  );
}

function Record({ s, act, busy }: Props) {
  const [field, setField] = useState("amount");
  const [value, setValue] = useState("");
  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    if (await act("record", "/api/record", { call_id: s.call.id, deal: s.call.deal_id, field, value })) setValue("");
  };
  const pick = field === "stage" ? ["Discovery", "Evaluation", "Negotiation", "Verbal yes"] : field === "email_permission" ? ["Allowed", "No email"] : null;
  return (
    <section>
      <h2>In the CRM now</h2>
      <p className="hint">{s.account}</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Field</th><th>Value</th><th>Last changed by</th></tr></thead>
          <tbody>{s.record.map((r) => <tr key={r.field}><td>{r.label}</td><td>{r.shown}</td><td>{r.by === "import" ? "First import" : r.by}</td></tr>)}</tbody>
        </table>
      </div>
      <h3>Tasks <span>{s.tasks.length}</span></h3>
      {s.tasks.length ? <ul>{s.tasks.map((t) => <li key={t.id}>{t.title}, due {t.due}</li>)}</ul> : <p className="hint">No tasks yet.</p>}
      <details>
        <summary>Change the CRM as the sales rep</summary>
        <p className="hint">Do this after you approve a change and before you save it. The agent must not overwrite you.</p>
        <form className="bar" onSubmit={(e) => void send(e)}>
          <select aria-label="Field" value={field} onChange={(e) => { setField(e.target.value); setValue(""); }}>
            {s.record.map((r) => <option key={r.field} value={r.field}>{r.label}</option>)}
          </select>
          {pick ? (
            <select aria-label="New value" required value={value} onChange={(e) => setValue(e.target.value)}>
              <option value="">Choose…</option>{pick.map((p) => <option key={p}>{p}</option>)}
            </select>
          ) : (
            <input aria-label="New value" required maxLength={60} type={field === "close_date" ? "date" : "text"} placeholder={field === "amount" ? "45000" : "New value"}
              value={value} onChange={(e) => setValue(e.target.value)} />
          )}
          <button disabled={!!busy}>Change it in the CRM</button>
        </form>
      </details>
    </section>
  );
}

const SAMPLE = `Sam: Thanks for the call. Any news on the order?
Dana: Yes, we will sign on March 2.
Dana: The budget is $12,500.
Sam: I will send the order form by February 5.`;

function OwnCall({ s, act, busy, done }: Props & { done: () => void }) {
  const [f, setF] = useState({ title: "", date: "2027-02-01", deal: s.deals[2].id, ours: "Sam", text: SAMPLE });
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  return (
    <section className="ownform">
      <h2>Use your own call</h2>
      <p>One line for each speaker: a name, a colon, the words. Use invented names. “Reset sample data” deletes the call.</p>
      <form onSubmit={async (e) => { e.preventDefault(); if (await act("own", "/api/calls", f)) done(); }}>
        <label>Name of the call <input maxLength={80} value={f.title} onChange={set("title")} placeholder="Your own call" /></label>
        <label>Day of the call <input type="date" required value={f.date} onChange={set("date")} /></label>
        <label>Deal <select value={f.deal} onChange={set("deal")}>{s.deals.map((d) => <option key={d.id} value={d.id}>{d.account}</option>)}</select></label>
        <label>Our side speaks as <input required maxLength={200} value={f.ours} onChange={set("ours")} /></label>
        <label className="wide">The call <textarea required rows={9} maxLength={20000} value={f.text} onChange={set("text")} /></label>
        <button className="main" disabled={!!busy}>{busy === "own" ? "Reading…" : "Read this call"}</button>
      </form>
    </section>
  );
}
