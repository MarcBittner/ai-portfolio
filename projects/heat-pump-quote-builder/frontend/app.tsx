import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";

type Value = string | number | null;
type Fact = { value: Value; quote: string; source: string };
type Field = { key: string; label: string; options: (string | number)[] | null };
type Sample = { id: string; title: string; customer: string; notes: string };
type Read = { facts: Record<string, Fact>; reader: string; rejected: { field: string; value: string; why: string }[] };
type Line = { id: string; label: string; amount: number; rule: string; math: string; uses: string[] };
type Slot = { crew: string | null; days: string[]; lead: string; crews: { crew: string; note: string }[] };
type Quote = { lines: Line[]; total: number; load_math: string; price_book: string; slot: Slot };
type Job = { id: number; customer: string; total: number; crew: string; days: string[]; steps: { step: string; date: string }[] };
type Report = { notes: number; wrong: number; rows: { field: string; right: number; missed: number; wrong: number; total: number }[] };

const visitor = (() => {
  const saved = sessionStorage.getItem("visitor");
  if (saved) return saved;
  const id = Math.random().toString(36).slice(2, 12);
  sessionStorage.setItem("visitor", id);
  return id;
})();

async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: { "content-type": "application/json", "x-visitor-id": visitor },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({ error: `server answered ${res.status}` }));
  if (!res.ok) throw new Error(data.error ?? `server answered ${res.status}`);
  return data as T;
}

const money = (n: number) => `${n < 0 ? "-" : ""}$${Math.abs(n).toLocaleString("en-US")}`;
const day = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });

function QuoteTab({ samples, fields }: { samples: Sample[]; fields: Field[] }) {
  const [sample, setSample] = useState(samples[0]);
  const [notes, setNotes] = useState(samples[0].notes);
  const [read, setRead] = useState<Read | null>(null);
  const [quote, setQuote] = useState<Quote | null>(null);
  const [open, setOpen] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [booked, setBooked] = useState("");
  const [asking, setAsking] = useState(false);
  const generation = useRef(0);

  const reset = () => { generation.current += 1; setAsking(false); setRead(null); setQuote(null); setError(""); setBooked(""); setOpen(""); };
  const pick = (s: Sample) => { setSample(s); setNotes(s.notes); reset(); };
  const run = async (label: string, work: () => Promise<void>) => {
    setBusy(label); setError("");
    try { await work(); } catch (e) { setError((e as Error).message); } finally { setBusy(""); }
  };
  const values = () => Object.fromEntries(Object.entries(read!.facts).map(([k, f]) => [k, f.value]));
  // Rules answer at once; the model's reading replaces them only if nobody has edited or priced in the meantime.
  const readNotes = () => {
    reset();
    const mine = generation.current;
    return run("read", async () => {
      const first = await api<Read>("/api/read", { notes, model: false });
      if (generation.current !== mine) return;
      setRead(first);
      setAsking(true);
      api<Read>("/api/read", { notes })
        .then((second) => { if (generation.current === mine) setRead(second); })
        .catch(() => undefined)
        .finally(() => setAsking(false));
    });
  };
  const price = () => run("price", async () => { generation.current += 1; setAsking(false); setBooked(""); setQuote(await api<Quote>("/api/quote", { facts: values() })); });
  const book = () => run("book", async () => {
    const slot = quote!.slot;
    await api("/api/book", { facts: values(), customer: sample.customer, crew: slot.crew, days: slot.days });
    setBooked(`Booked crew ${slot.crew}, ${slot.days.map(day).join(" and ")}. See the install board.`);
  });
  const edit = (key: string, value: string) => {
    generation.current += 1; setAsking(false);
    setRead({ ...read!, facts: { ...read!.facts, [key]: { value: value === "" ? null : value, quote: "", source: value === "" ? "missing" : "edited" } } });
    setQuote(null); setError(""); setBooked("");
  };
  const typed = (f: Field, v: string) => (f.options && typeof f.options[0] === "number" && v !== "" ? Number(v) : v);
  const missing = read ? fields.filter((f) => read.facts[f.key].value === null) : [];

  return (
    <>
      <div className="card">
        <h2>1. Site-visit notes</h2>
        <div className="row">
          {samples.map((s) => <button key={s.id} className={s.id === sample.id ? "on" : ""} onClick={() => pick(s)}>{s.title}</button>)}
        </div>
        <textarea aria-label="Site-visit notes" value={notes} maxLength={2000} onChange={(e) => { setNotes(e.target.value); reset(); }} />
        <div className="row" style={{ marginTop: 8, marginBottom: 0 }}>
          <button className="go" onClick={readNotes} disabled={busy !== ""}>{busy === "read" ? "Reading…" : "Read notes"}</button>
        </div>
      </div>
      {error && <div className="msg" role="alert">{error}</div>}
      {read && (
        <div className="cols">
          <div className="card">
            <h2>2. Check the facts</h2>
            <p className="mute">Read by: <b data-testid="reader">{asking ? "rules (a model is also reading, this can take a minute)" : read.reader.replace("offline rules (no model answered)", "offline rules")}</b>. A fact is accepted only with a quote found in the notes.</p>
            <table><tbody>
              {fields.map((f) => {
                const fact = read.facts[f.key];
                return (
                  <tr key={f.key}>
                    <td>{f.label}{fact.quote && <span className="quote">“{fact.quote}”</span>}</td>
                    <td style={{ width: 150 }}>
                      {f.options ? (
                        <select aria-label={f.label} value={String(fact.value ?? "")} onChange={(e) => edit(f.key, String(typed(f, e.target.value)))}>
                          <option value="">not stated</option>
                          {f.options.map((o) => <option key={o} value={o}>{o}</option>)}
                        </select>
                      ) : (
                        <input aria-label={f.label} inputMode="numeric" value={String(fact.value ?? "")} placeholder="not stated" onChange={(e) => edit(f.key, e.target.value)} />
                      )}
                    </td>
                    <td style={{ width: 80 }}><span className={`tag ${fact.source}`}>{fact.source}</span></td>
                  </tr>
                );
              })}
            </tbody></table>
            {read.rejected.length > 0 && <p className="mute">Rejected from the model: {read.rejected.map((r) => `${r.field} = ${r.value}`).join(", ")} ({read.rejected[0].why}).</p>}
            {missing.length > 0 && <div className="msg">No quote yet: confirm {missing.map((f) => f.label.toLowerCase()).join(", ")} with the homeowner.</div>}
            <button className="go" onClick={price} disabled={busy !== "" || missing.length > 0}>Build quote</button>
          </div>
          {quote && (
            <div>
              <div className="card">
                <h2>3. Quote</h2>
                <p className="mute">{quote.load_math}. Click any line to see where the figure came from.</p>
                <table><tbody>
                  {quote.lines.map((l) => [
                    <tr key={l.id} className="line" onClick={() => setOpen(open === l.id ? "" : l.id)}>
                      <td>{open === l.id ? "▾" : "▸"} {l.label}</td>
                      <td className="num">{money(l.amount)}</td>
                    </tr>,
                    open === l.id && (
                      <tr key={`${l.id}-why`} className="why"><td colSpan={2}>
                        <div><b>Rule:</b> {l.rule}</div>
                        <div><b>Arithmetic:</b> {l.math}</div>
                        {l.uses.map((k) => (
                          <div key={k}><b>{fields.find((f) => f.key === k)?.label}:</b> {String(read.facts[k].value)}
                            {read.facts[k].quote ? <span className="quote">from the notes: “{read.facts[k].quote}”</span> : <span className="quote">{read.facts[k].source === "edited" ? "entered by a person" : "assumed default"}</span>}
                          </div>
                        ))}
                      </td></tr>
                    ),
                  ])}
                  <tr className="total"><td>Total</td><td className="num" data-testid="total">{money(quote.total)}</td></tr>
                </tbody></table>
                <p className="mute">{quote.price_book}. The model never sets a price.</p>
              </div>
              <div className="card">
                <h2>4. Proposed install slot</h2>
                {quote.slot.crew ? <p><b>Crew {quote.slot.crew}</b>: {quote.slot.days.map(day).join(", ")}</p> : <p>No crew has an opening.</p>}
                <p className="mute">{quote.slot.lead}.</p>
                <ul className="mute">{quote.slot.crews.map((c) => <li key={c.crew}>Crew {c.crew}: {c.note}</li>)}</ul>
                {booked ? <div className="msg ok">{booked}</div> : <button className="go" onClick={book} disabled={busy !== "" || !quote.slot.crew}>Approve quote and book</button>}
              </div>
            </div>
          )}
        </div>
      )}
    </>
  );
}

function BoardTab() {
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<{ jobs: Job[] }>("/api/board").then((d) => setJobs(d.jobs)).catch((e) => setError(e.message)); }, []);
  if (error) return <div className="msg">{error}</div>;
  if (!jobs) return <p>Loading…</p>;
  if (!jobs.length) return <div className="card">No installs booked yet. Build a quote and approve it.</div>;
  return (
    <>
      {jobs.map((j) => (
        <div className="card" key={j.id}>
          <h2>{j.customer} · crew {j.crew} · {money(j.total)}</h2>
          <table><tbody>{j.steps.map((s) => <tr key={s.step}><td>{s.step}</td><td className="num">{day(s.date)}</td></tr>)}</tbody></table>
        </div>
      ))}
    </>
  );
}

function EvalTab() {
  const [report, setReport] = useState<Report | null>(null);
  useEffect(() => { api<Report>("/api/eval").then(setReport).catch(() => setReport(null)); }, []);
  if (!report) return <p>Loading…</p>;
  return (
    <div className="card">
      <h2>How well the offline reader does, per field</h2>
      <p className="mute">{report.notes} hand-labelled notes, some phrased to be hard. “Missed” leaves a blank for a person to fill. “Wrong” is the one that matters.</p>
      <table>
        <thead><tr><th>Field</th><th className="num">Right</th><th className="num">Missed</th><th className="num">Wrong</th></tr></thead>
        <tbody>{report.rows.map((r) => <tr key={r.field}><td>{r.field}</td><td className="num">{r.right} / {r.total}</td><td className="num">{r.missed}</td><td className="num">{r.wrong}</td></tr>)}</tbody>
      </table>
    </div>
  );
}

function App() {
  const [config, setConfig] = useState<{ samples: Sample[]; fields: Field[] } | null>(null);
  const [tab, setTab] = useState("quote");
  useEffect(() => { api<{ samples: Sample[]; fields: Field[] }>("/api/config").then(setConfig); }, []);
  return (
    <>
      <h1>Heat pump quote builder</h1>
      <p className="sub">From site-visit notes to a priced quote you can trace line by line, a crew and an install date. Sample data, fictional prices.</p>
      <nav>
        {[["quote", "Quote a home"], ["board", "Install board"], ["eval", "Reader accuracy"]].map(([id, label]) => (
          <button key={id} className={tab === id ? "on" : ""} onClick={() => setTab(id)}>{label}</button>
        ))}
      </nav>
      {config && <div style={{ display: tab === "quote" ? "block" : "none" }}><QuoteTab samples={config.samples} fields={config.fields} /></div>}
      {tab === "board" && <BoardTab />}
      {tab === "eval" && <EvalTab />}
      <p className="mute">React + TypeScript front end, Django API. <a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/heat-pump-quote-builder">Code and technical details</a></p>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
