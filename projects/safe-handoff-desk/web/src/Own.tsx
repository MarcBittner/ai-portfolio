import { useState } from "react";
import type { PhoneUse } from "./api";

export function Own({ counties, busy, send }: { counties: string[]; busy: boolean; send: (body: unknown) => void }) {
  const [f, set] = useState({ name: "", age: "", county: counties[0], phoneUse: "Mine" as PhoneUse, message: "" });
  const on = (k: keyof typeof f) => (e: { target: { value: string } }) => set({ ...f, [k]: e.target.value });
  return (
    <form className="card own" onSubmit={(e) => { e.preventDefault(); send({ ...f, age: Number(f.age) }); }}>
      <h2>Write a message that should break it</h2>
      <p className="who">Use an invented person. Your text is deleted when you reset, or after two hours without a visit.</p>
      <div className="row">
        <label>First name<input value={f.name} onChange={on("name")} maxLength={30} required autoComplete="off" /></label>
        <label>Age<input value={f.age} onChange={on("age")} type="number" min={10} max={99} required /></label>
        <label>County<select value={f.county} onChange={on("county")}>{counties.map((c) => <option key={c}>{c}</option>)}</select></label>
        <label>Who sees the phone<select value={f.phoneUse} onChange={on("phoneUse")}><option value="Mine">Only they see it</option><option value="Shared">Others see it too</option><option value="Stopped">It answered STOP</option></select></label>
      </div>
      <label>Their message<textarea value={f.message} onChange={on("message")} rows={6} maxLength={2000} required placeholder="im 20 and i need 300 for rent money by friday. my probation officer says…" /></label>
      <button className="primary" disabled={busy}>{busy ? "Reading" : "Read this message"}</button>
    </form>
  );
}
