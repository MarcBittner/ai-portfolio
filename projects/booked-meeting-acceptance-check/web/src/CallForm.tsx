import { useState } from "react";
import { api, ApiError, type Call, type Rule } from "./api";

const today = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
const EXAMPLE = "Rep: How do you handle this today?\nBuyer: ...\nRep: Who decides on a tool like this?\nBuyer: ...";

export function CallForm({ rule, start, onDone, onClose }: {
  rule: Rule; start: Call | null; onDone: (c: Call) => Promise<boolean>; onClose: () => void;
}) {
  const [c, setC] = useState<Call>(() => start ?? {
    id: "", company: "", contact: "", title: "", industry: rule.industries[0], region: rule.regions[0], employees: null,
    invited: [], call_date: today(), meeting: "", transcript: "", rep_name: "", ai: [], tries: {},
  });
  const [people, setPeople] = useState(c.employees ? String(c.employees) : "");
  const [invited, setInvited] = useState(c.invited.join(", "));
  const [speakers, setSpeakers] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k: keyof Call) => (e: { target: { value: string } }) => setC({ ...c, [k]: e.target.value });
  const options = (known: string[], now: string) => [...new Set([...known, "Other", now])].map((x) => <option key={x}>{x}</option>);

  const submit = async (rep = c.rep_name) => {
    if (busy) return;
    if (!c.company.trim() || !c.contact.trim()) return setError("Fill in the company and the contact.");
    if (!c.call_date) return setError("Fill in the day of the call. Dates like \"in March\" are worked out from it.");
    if (!c.transcript.trim()) return setError("Paste the call first.");
    if (people.trim() && !/^[1-9]\d{0,6}$/.test(people.trim())) return setError("Employees must be a whole number, or empty if you do not know.");
    setBusy(true); setError("");
    const next: Call = {
      ...c, id: c.id || `own-${Date.now()}`, rep_name: rep, employees: people.trim() ? +people : null,
      invited: invited.split(",").map((x) => x.trim()).filter(Boolean).slice(0, 10),
      ai: start && start.transcript !== c.transcript ? [] : c.ai,
    };
    try {
      await api.check(next, rule);
      if (!(await onDone(next))) setBusy(false);
    } catch (e) {
      setC({ ...c, rep_name: rep });
      setSpeakers(e instanceof ApiError ? e.speakers : []);
      setError(e instanceof ApiError ? e.message : "Something went wrong. Try again.");
      setBusy(false);
    }
  };

  return (
    <form className="panel" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
      <div className="bar"><h3>{start ? `Edit ${start.company}` : "Check my own call"}</h3><button type="button" onClick={onClose}>Close</button></div>
      <label>The call, one line for each speaker
        <textarea rows={8} maxLength={20000} value={c.transcript} onChange={set("transcript")} placeholder={EXAMPLE} />
      </label>
      <div className="fields">
        <label>Company<input value={c.company} maxLength={80} onChange={set("company")} /></label>
        <label>Contact<input value={c.contact} maxLength={80} onChange={set("contact")} /></label>
        <label>Job title<input value={c.title} maxLength={80} onChange={set("title")} /></label>
        <label>Employees in the CRM<input inputMode="numeric" maxLength={7} value={people} onChange={(e) => setPeople(e.target.value)} placeholder="Empty if unknown" /></label>
        <label>Industry<select value={c.industry} onChange={set("industry")}>{options(rule.industries, c.industry)}</select></label>
        <label>Region<select value={c.region} onChange={set("region")}>{options(rule.regions, c.region)}</select></label>
        <label>Day of the call<input type="date" value={c.call_date} onChange={set("call_date")} /></label>
        <label>Meeting time on the invite<input value={c.meeting} maxLength={60} onChange={set("meeting")} placeholder="Tue 12 Jan, 10:00" /></label>
        <label>Others invited (roles)<input value={invited} maxLength={200} onChange={(e) => setInvited(e.target.value)} placeholder="COO, IT manager" /></label>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {speakers.length > 0 && <p className="tries">My rep is:{speakers.map((s) => <button type="button" key={s} onClick={() => void submit(s)}>{s}</button>)}</p>}
      <button className="primary" disabled={busy}>{busy ? "Checking..." : "Check this call"}</button>
    </form>
  );
}
