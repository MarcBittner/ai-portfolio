import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Field, LABEL, Parcel, Transfer } from "../src/types";

type State = {
  samples: { id: string; title: string; hint: string; text: string }[];
  roll: Parcel[];
  transfers: Transfer[];
  stats: { read: number; ready: number; review: number; approved: number; returned: number };
  threshold: number;
};

async function call<T>(url: string, body?: unknown): Promise<T> {
  const res = await fetch(url, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error ?? `HTTP ${res.status}`);
  return data as T;
}

function App() {
  const [state, setState] = useState<State | null>(null);
  const [sample, setSample] = useState("clean");
  const [text, setText] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    call<State>("/api/state").then((s) => {
      setState(s);
      setText(s.samples[0].text);
    }, (e) => setError(e.message));
  }, []);

  if (!state) return <p style={{ padding: 24 }}>{error || "Loading..."}</p>;
  const current = state.transfers.find((t) => t.id === open);

  const read = async (useModel: boolean) => {
    setBusy(useModel ? "Asking the model. A small free model can take up to a minute..." : "Reading...");
    setError("");
    try {
      const s = await call<State & { transfer: Transfer }>("/api/read", { sampleId: sample, text, useModel });
      setState(s);
      setOpen(s.transfer.id);
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy("");
  };

  return (
    <>
      <header>
        <h1>Deed reader: ownership changes for the tax roll</h1>
        <p>When a property sells, someone in the assessor's office retypes the deed into the tax system. Here the deed is read automatically, each field gets a confidence score, and only the unclear ones wait for a clerk. Nothing changes the roll without a person's approval.</p>
      </header>
      <main>
        <aside>
          <div className="card">
            <h2>Try a sample deed</h2>
            {state.samples.map((s) => (
              <button key={s.id} className={`sample${s.id === sample ? " on" : ""}`} data-sample={s.id}
                onClick={() => { setSample(s.id); setText(s.text); setOpen(null); setError(""); }}>
                <b>{s.title}</b>
                <small>{s.hint}</small>
              </button>
            ))}
          </div>
          <div className="card">
            <h2>Clerk queue</h2>
            {state.transfers.length === 0 && <p className="note">No deeds read yet.</p>}
            {state.transfers.map((t) => (
              <button key={t.id} className={`sample${t.id === open ? " on" : ""}`} onClick={() => setOpen(t.id)}>
                {t.id} {t.title} <Status t={t} />
              </button>
            ))}
            {state.transfers.length > 0 && <button onClick={async () => { setState(await call<State>("/api/reset", {})); setOpen(null); }}>Start over</button>}
          </div>
        </aside>
        <section>
          <div className="card stats" id="stats">
            <span><b>{state.stats.read}</b>deeds read</span>
            <span><b>{state.stats.ready}</b>ready to approve</span>
            <span><b>{state.stats.review}</b>need a clerk</span>
            <span><b>{state.stats.approved}</b>on the roll</span>
            <span><b>{state.stats.returned}</b>returned</span>
          </div>
          <div className="card">
            <h2>The deed (edit it, or paste your own made-up one)</h2>
            <textarea value={text} maxLength={4000} onChange={(e) => setText(e.target.value)} aria-label="Deed text" />
            <div className="row">
              <button className="main" id="read" disabled={!!busy} onClick={() => read(false)}>Read the deed</button>
              <button id="read-ai" disabled={!!busy} onClick={() => read(true)}>Read with AI too</button>
              <span className="note">{busy}</span>
              {error && <span className="error">{error}</span>}
            </div>
          </div>
          {current && <Review key={current.id} t={current} threshold={state.threshold} onDone={setState} />}
          <div className="card" id="roll">
            <h2>Tax roll (sample county)</h2>
            <table>
              <thead><tr><th>Parcel</th><th>Owner on record</th><th>Address</th></tr></thead>
              <tbody>{state.roll.map((p) => <tr key={p.parcelId}><td>{p.parcelId}</td><td>{p.owner}</td><td>{p.address}</td></tr>)}</tbody>
            </table>
          </div>
        </section>
      </main>
    </>
  );
}

function Status({ t }: { t: Transfer }) {
  if (t.decision) return <span className={`pill ${t.decision.action === "approved" ? "ok" : "warn"}`}>{t.decision.action}</span>;
  return <span className={`pill ${t.status === "ready" ? "ok" : "warn"}`}>{t.status === "ready" ? "ready" : "needs a clerk"}</span>;
}

function Review({ t, threshold, onDone }: { t: Transfer; threshold: number; onDone: (s: State) => void }) {
  const [values, setValues] = useState<Partial<Record<Field, string>>>({});
  const [confirmed, setConfirmed] = useState<Field[]>([]);
  const [error, setError] = useState("");

  const decide = async (action: "approve" | "return") => {
    setError("");
    try {
      onDone(await call<State>(`/api/transfers/${t.id}/decide`, { action, values, confirmed }));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <div className="card" id="review">
      <h2>{t.id}: what was read</h2>
      <p><Status t={t} /> <span className="note" id="reader">{t.reader}</span></p>
      {t.flags.map((f) => <p key={f} className="flag">{f}</p>)}
      <table>
        <thead><tr><th>Field</th><th>Value</th><th>Confidence</th><th>Why</th></tr></thead>
        <tbody>
          {t.fields.map((f) => {
            const low = f.confidence < threshold;
            return (
              <tr key={f.field} className={low ? "low" : ""}>
                <td>{LABEL[f.field]}</td>
                <td>
                  {low && !t.decision ? (
                    <input type="text" data-field={f.field} aria-label={LABEL[f.field]} value={values[f.field] ?? f.value ?? ""} onChange={(e) => setValues({ ...values, [f.field]: e.target.value })} />
                  ) : (f.value ?? "(none)")}
                </td>
                <td><span className={`pill ${low ? "warn" : "ok"}`}>{Math.round(f.confidence * 100)}%</span></td>
                <td className="note">
                  {f.notes.join(" ")}
                  {f.suggestion && !t.decision && <div><button data-use={f.field} onClick={() => setValues({ ...values, [f.field]: f.suggestion })}>Use {f.suggestion}</button></div>}
                  {low && !t.decision && (
                    <label style={{ display: "block" }}>
                      <input type="checkbox" data-confirm={f.field} checked={confirmed.includes(f.field)} onChange={(e) => setConfirmed(e.target.checked ? [...confirmed, f.field] : confirmed.filter((x) => x !== f.field))} /> I checked this
                    </label>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {t.decision ? (
        <p id="decision"><b>{t.decision.note}</b>{t.decision.changed.length > 0 && ` Corrected by the clerk: ${t.decision.changed.map((c) => LABEL[c]).join(", ")}.`}</p>
      ) : (
        <div className="row">
          <button className="main" id="approve" onClick={() => decide("approve")}>Approve and update the tax roll</button>
          <button id="return" onClick={() => decide("return")}>Return to filer</button>
          {error && <span className="error" id="decide-error">{error}</span>}
        </div>
      )}
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
