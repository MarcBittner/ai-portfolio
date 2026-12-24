import { useEffect, useRef, useState } from "react";
import { readText } from "./api";
import type { Agreement, Answer, Portfolio, Reading, Terms } from "./types";
import { PURPOSES, addAgreement, applyReading, replaceAgreement } from "./view";

const CLAUSES: [keyof Terms & ("train" | "outside" | "abroad" | "link"), string][] = [
  ["train", "Train a model on the data"], ["outside", "Send data to an outside vendor"],
  ["abroad", "Process outside the United States"], ["link", "Link with another person-level source"]];
const LONGEST = 60_000;
const ANSWERS: Record<Answer, string> = {
  yes: "Allowed", ask: "Needs written approval", no: "Forbidden", silent: "Not mentioned, so ask",
};

/** The model's own answer in words, for a line where it and the plain rules differ. */
function inWords(value: unknown): string {
  if (Array.isArray(value)) return value.map((v) => PURPOSES[v] ?? v).join(", ");
  if (typeof value === "boolean") return value ? "yes" : "not asked for";
  return ANSWERS[value as Answer] ?? String(value);
}

function Line({ label, term, quotes, confirm, says, children }: {
  label: string; term: keyof Terms; quotes: Record<string, string>; confirm: string[]; says?: Reading["model_says"]; children: React.ReactNode;
}) {
  return <tr className={confirm.includes(term) ? "check" : ""}>
    <th scope="row">{label}</th><td>{children}</td>
    <td className="quote">{quotes[term] ? <q>{quotes[term]}</q> : <span className="small">Not in the text</span>}
      {confirm.includes(term) && <div className="over">
        {says?.[term] !== undefined ? <>The model reads this as: {inWords(says[term])}. The plain rules differ, so the stricter answer is set. </>
          : "The two readings differ here. "}Check this line.</div>}</td></tr>;
}

export function Agreements({ portfolio, busy, onChange, onDone }: {
  portfolio: Portfolio; busy: boolean; onChange: (p: Portfolio) => Promise<boolean>; onDone: () => void;
}) {
  const [id, setId] = useState(portfolio.agreements[0]?.id ?? "");
  const saved = portfolio.agreements.find((a) => a.id === id) ?? portfolio.agreements[0];
  const [draft, setDraft] = useState<Agreement | undefined>(saved);
  const [reading, setReading] = useState<Reading | null>(null);
  const [state, setState] = useState("");
  const terms = useRef<HTMLDivElement>(null);

  const key = JSON.stringify(saved);
  useEffect(() => { setDraft(saved); setReading(null); setState(""); }, [key]);

  const add = async () => {
    const [next, added] = addAgreement(portfolio, `New agreement ${portfolio.agreements.length + 1}`);
    if (await onChange(next)) setId(added);
  };
  if (!saved || !draft) return <section className="panel"><p>No agreements yet.</p><button onClick={add}>Add an agreement</button></section>;

  const term = (part: Partial<Terms>) => {
    const keys = Object.keys(part);
    setDraft({ ...draft, terms: { ...draft.terms, ...part }, confirm: draft.confirm.filter((c) => !keys.includes(c)) });
  };
  const read = async () => {
    setState("Reading");
    try {
      const r = await readText(draft.text);
      setReading(r);
      setDraft((d) => d && applyReading(d, d.text, r));
      setState("Read. Check the terms, then press Use these terms.");
      if (window.innerWidth < 1100) terms.current?.scrollIntoView({ behavior: "smooth" });
    } catch (e) {
      setState((e as Error).message);
    }
  };
  const t = draft.terms;
  const tooLong = draft.text.length > LONGEST;
  const stale = draft.text !== saved.text && !reading;
  const changed = JSON.stringify(draft) !== JSON.stringify(saved);
  const line = { quotes: draft.quotes, confirm: draft.confirm, says: reading?.model_says };
  const used = portfolio.tables.filter((x) => x.agreements.includes(saved.id)).map((x) => x.name);

  return (
    <section>
      <h1>What each data use agreement allows</h1>
      <p>Paste the real wording. Each term below shows the sentence it came from, and every plan follows these terms through
        all the tables built from the data. If this server has a language model set, the text is also sent to it.</p>
      <div className="row">
        <label>Agreement <select value={saved.id} onChange={(e) => setId(e.target.value)}>
          {portfolio.agreements.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
        <button onClick={add} disabled={busy || portfolio.agreements.length >= 20}>Add an agreement</button>
      </div>
      <div className="two">
        <div className="panel">
          <label className="block">Name <input value={draft.name} maxLength={90} onChange={(e) => setDraft({ ...draft, name: e.target.value })} /></label>
          <label className="block">Data owner <input value={draft.owner} maxLength={90} onChange={(e) => setDraft({ ...draft, owner: e.target.value })} /></label>
          <label><input type="checkbox" checked={draft.person_level} onChange={(e) => setDraft({ ...draft, person_level: e.target.checked })} />
            {" "}Person-level data (rows about single people)</label>
          <label className="block">Agreement text
            <textarea rows={16} value={draft.text}
              onChange={(e) => { setDraft({ ...draft, text: e.target.value }); setReading(null); setState(""); }} /></label>
          <button className="main" onClick={read} disabled={!draft.text.trim() || tooLong || state === "Reading"}>Read the agreement</button>{" "}
          <span role="status" className="small">{state}</span>
          {tooLong && <p className="over" role="alert">This text has {draft.text.length.toLocaleString("en-US")} characters. The limit is {LONGEST.toLocaleString("en-US")}. Paste only the clauses on use, sharing and term.</p>}
          <p className="small">Feeds: {used.join(", ") || "no table yet"}</p>
        </div>
        <div className="panel" ref={terms}>
          <h2>Terms the plan uses</h2>
          {reading && <p className="source">Read by: <b>{reading.source}</b></p>}
          {reading?.rejected.map((r) => <p className="over" key={r}>Thrown away, {r}.</p>)}
          {stale && <p className="over">The text changed. Press Read the agreement to update the terms.</p>}
          <div className="scroll"><table className="terms"><tbody>
            <Line label="Permitted purposes" term="purposes" {...line}>
              {Object.entries(PURPOSES).map(([k, v]) => <label key={k} className="block"><input type="checkbox"
                checked={t.purposes?.includes(k) ?? false} onChange={(e) => {
                  const next = e.target.checked ? [...(t.purposes ?? []), k] : (t.purposes ?? []).filter((x) => x !== k);
                  term({ purposes: next.length ? next : null });
                }} /> {v}</label>)}</Line>
            {CLAUSES.map(([k, label]) => <Line key={k} label={label} term={k} {...line}>
              <select aria-label={label} value={t[k]} onChange={(e) => term({ [k]: e.target.value as Answer })}>
                {Object.entries(ANSWERS).map(([a, text]) => <option key={a} value={a}>{text}</option>)}</select></Line>)}
            <Line label="A person must decide" term="human_review" {...line}>
              <select aria-label="A person must decide" value={String(t.human_review ?? false)}
                onChange={(e) => term({ human_review: e.target.value === "true" })}>
                <option value="true">Yes</option><option value="false">Not asked for</option></select></Line>
            <Line label="Smallest count that may be shown" term="smallest_cell" {...line}>
              <input type="number" aria-label="Smallest count" min={1} max={1000} value={t.smallest_cell ?? ""} style={{ width: 80 }}
                onChange={(e) => term({ smallest_cell: whole(e.target.value, 1, 1000) })} />
              {!t.smallest_cell && draft.person_level && <span className="small"> 11 is used</span>}</Line>
            <Line label="Ends on" term="ends" {...line}>
              <input type="date" aria-label="Ends on" value={t.ends ?? ""} onChange={(e) => term({ ends: e.target.value || null })} /></Line>
            <Line label="Days to answer a request" term="notice_days" {...line}>
              <input type="number" aria-label="Days to answer" min={0} max={365} value={t.notice_days ?? ""} style={{ width: 80 }}
                onChange={(e) => term({ notice_days: whole(e.target.value, 0, 365) })} />
              {t.notice_days === null && <span className="small"> 30 is used</span>}</Line>
          </tbody></table></div>
          <button className="main" disabled={busy || !changed || stale || tooLong || !draft.name.trim() || !draft.owner.trim()}
            onClick={async () => { if (await onChange(replaceAgreement(portfolio, draft))) onDone(); }}>Use these terms</button>
        </div>
      </div>
    </section>
  );
}

function whole(text: string, min: number, max: number): number | null {
  const n = Math.round(Number(text));
  return text === "" || !Number.isFinite(n) ? null : Math.min(max, Math.max(min, n));
}
