import { useState } from "react";
import { api, message } from "./api";
import type { Change } from "./App";
import { FormFields } from "./FormFields";
import { many, newId } from "./state";
import type { Files, Form, State } from "./types";

const EXAMPLE = `=== visits.py
import requests

visits = db.execute("SELECT id, phone, visit_date FROM visits WHERE visit_date = date('now', '+1 day')").fetchall()
for visit in visits:
    requests.post("https://sms-gateway.example/send", json={"to": visit["phone"], "text": "See you tomorrow"})
=== requirements.txt
requests>=2
`;
const EMPTY: Form = {
  id: "mine-1", name: "", builder: "A colleague", department: "", purpose: "", people: 5, audience: "team", data: "internal", action: "drafts",
  hours: 1, measured: false, revenue: 0, run_cost: 0, live: false, backup: "", covered_by: "",
};

export function NewApp({ state, change }: { state: State; change: Change }) {
  const [form, setForm] = useState(EMPTY);
  const [text, setText] = useState("");
  const [files, setFiles] = useState<Files | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const full = state.added.length >= 4;

  async function upload(file: File | undefined) {
    if (!file) return;
    setError("");
    try { setFiles((await api.readFile(file)).files); setText(""); }
    catch (e) { setFiles(null); setError(message(e)); }
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.name.trim()) return setError("Give the app a name");
    if (!files && !text.trim()) return setError("Paste the code or choose a file");
    setBusy(true);
    try {
      const source = files ?? (await api.readText(text)).files;
      const id = newId(state);
      const added = { form: { ...form, id, name: form.name.trim() }, files: source };
      await api.board({ ...state, added: [...state.added, added] });
      change((s) => ({ ...s, added: [...s.added, added] }));
      location.hash = `#/app/${id}`;
    } catch (x) { setError(message(x)); setBusy(false); }
  }

  return (
    <form onSubmit={submit}>
      <div className="lead">
        <h1>Check an app a colleague built</h1>
        <p>Fill in what they told you and hand in the code. The app joins the plan next to the others. The code is read, never run, and the server does not keep it.</p>
      </div>
      {error && <p role="alert" className="alert">{error}</p>}
      {full && <p className="alert">You can add four apps. Remove one first.</p>}
      <section className="panel">
        <h2>What the builder told you</h2>
        <div className="fields">
          <label>Name of the app<input value={form.name} maxLength={80} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
          <label>Who built it<input value={form.builder} maxLength={200} onChange={(e) => setForm({ ...form, builder: e.target.value })} /></label>
        </div>
        <FormFields form={form} onChange={(f) => setForm({ ...form, ...f })} />
      </section>
      <section className="panel">
        <h2>The code</h2>
        <div className="row">
          <label className="button">Choose a .py or .zip file<input type="file" accept=".py,.zip,.txt" onChange={(e) => { void upload(e.target.files?.[0]); e.target.value = ""; }} /></label>
          <button type="button" onClick={() => { setText(EXAMPLE); setFiles(null); setForm({ ...form, name: form.name || "Visit reminder" }); }}>Use an example</button>
        </div>
        {files ? <p>{many(Object.keys(files).length, "file")}: {Object.keys(files).join(", ")} <button type="button" className="link" onClick={() => setFiles(null)}>Paste instead</button></p> : (
          <label>Or paste it. A line such as <code>=== app.py</code> starts a new file.
            <textarea className="paste" spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} /></label>
        )}
        <small>Only Python is followed. Files in other languages are reported as not read. Up to 40 files and 200 KB.</small>
      </section>
      <button className="primary" disabled={busy || full}>{busy ? "Checking…" : "Check this app"}</button>
    </form>
  );
}
