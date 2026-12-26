import { useState } from "react";
import { STATES, save } from "./App";
import { CHANNELS, FACTS, JOBS, applyFix, checkFlow, redraw, standing, wayIn } from "./engine";
import type { Assumptions, Deal, Step, Way } from "./engine";
import { LIMITS, readNumber, replyFacts, salesPlay, usd } from "./io";

interface Props {
  deal: Deal; deals: Deal[]; capacity: number; rules: Assumptions; inPlan: boolean; diff: string;
  onChange: (d: Deal, what: string, field?: string) => void; onLeave: () => void; onCapacity: (more: number) => void; onClose: () => void; onDelete: () => void;
}
const WHO = { ai: "AI", person: "Person", system: "Fixed message" };

function StepEditor({ step, onSave, onRemove }: { step: Step; onSave: (s: Step) => void; onRemove?: () => void }) {
  const [s, set] = useState(step);
  const pick = (k: "channel" | "direction" | "by" | "job", label: string, options: Record<string, string>) =>
    <label>{label}<select value={s[k]} onChange={(e) => set({ ...s, [k]: e.target.value } as Step)}>{Object.entries(options).map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>;
  const flag = (k: "consent" | "disclosed" | "person" | "fallback", label: string) =>
    <label className="check"><input type="checkbox" checked={s[k]} onChange={(e) => set({ ...s, [k]: e.target.checked, ...(k === "consent" ? { collect: false } : {}) })} />{label}</label>;
  return (
    <form className="editor" onSubmit={(e) => { e.preventDefault(); onSave({ ...s, label: s.label.trim() || JOBS[s.job] }); }}>
      <label>What happens<input value={s.label} maxLength={80} onChange={(e) => set({ ...s, label: e.target.value })} /></label>
      {pick("channel", "Channel", CHANNELS)}{pick("direction", "Who starts it", { out: "The bank", in: "The customer" })}{pick("by", "Handled by", WHO)}{pick("job", "Job", JOBS)}
      {flag("consent", "Consent is on record")}{flag("disclosed", "The AI says it is an AI")}{flag("person", "A person can take over")}{flag("fallback", "Falls back to SMS")}
      <div className="btns"><button className="main">Save step</button>{onRemove && <button type="button" onClick={onRemove}>Remove step</button>}</div>
    </form>
  );
}

export default function DealView({ deal, deals, capacity, rules, inPlan, diff, onChange, onLeave, onCapacity, onClose, onDelete }: Props) {
  const [edit, setEdit] = useState<string | null>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [reply, setReply] = useState<{ text: string; note: string; of: string } | null>(null);
  const [waiting, setWaiting] = useState(false);
  const s = standing(deal, rules);
  const found = checkFlow(deal, rules);
  const state = inPlan ? "in" : s.state;
  const ways = wayIn(deals, deal.id, capacity, rules);
  const facts = replyFacts(deals, deal.id, capacity, rules);
  const name = (id: string) => deals.find((d) => d.id === id)?.name ?? id;

  function field(k: string, text: string) {
    setDraft({ ...draft, [k]: text });
    try {
      const n = readNumber(k, text);
      if (n !== deal[k as "value"]) onChange({ ...deal, [k]: n }, `${deal.name}, ${LIMITS[k][2].toLowerCase()} ${n.toLocaleString("en-US")}`, k);
    } catch { /* shown under the fields */ }
  }
  const fault = (k: string) => { try { if (draft[k] !== undefined) readNumber(k, draft[k]); return ""; } catch (e) { return `${(e as Error).message} The plan still uses ${deal[k as "value"].toLocaleString("en-US")}.`; } };
  /** A good number stays as typed until the field is left, so that "4." can become 4.5. */
  function leave(k: string) {
    onLeave();
    if (!fault(k)) { const next = { ...draft }; delete next[k]; setDraft(next); }
  }
  function take(w: Way) {
    if (w.kind === "redraw") {
      const r = redraw(deal, rules);
      onChange({ ...r.deal, start: Math.max(deal.start, standing(r.deal, rules).lead) }, `${deal.name} redrawn`);
    } else if (w.kind === "date") onChange({ ...deal, start: s.lead }, `${deal.name} starts in week ${s.lead}`);
    else if (w.kind === "hours") onChange({ ...deal, hours: w.hours! }, `${deal.name} asks for ${w.hours} hours`);
    else if (w.kind === "capacity") onCapacity(w.hours!);
    else { const k = FACTS.find(([, n]) => w.text.includes(n))![0]; onChange({ ...deal, [k]: true }, `${deal.name}: ${FACTS.find(([x]) => x === k)![1]}`); }
  }
  async function write() {
    setWaiting(true);
    const of = JSON.stringify(facts);
    try {
      const r = await fetch("/api/reply", { method: "POST", headers: { "content-type": "application/json" }, body: of, signal: AbortSignal.timeout(45_000) });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail);
      setReply({ text: d.text, note: d.note, of });
    } catch { setReply({ text: "", note: "The server did not answer. The plan is safe in your browser. Try again in a moment.", of }); }
    setWaiting(false);
  }
  const setFlow = (flow: Step[], what: string) => { setEdit(null); onChange({ ...deal, flow }, what); };
  const times = found.filter((f) => f.kind === "time");

  return (
    <section className="deal" aria-label={deal.name}>
      <div className="bar"><h2>{deal.name}</h2><button onClick={onClose}>Close</button></div>
      <p><span className={`tag ${STATES[state][1]}`}>{STATES[state][0]}</span> {facts.when && <b>{facts.when}. </b>}{facts.reasons.join(" ")}</p>
      {diff && <p className="diff">{diff}</p>}

      <h3>The agent's conversation, as the bank would run it</h3>
      <ol className="flow">{deal.flow.map((x) => {
        const stops = found.filter((f) => f.step === x.id && f.kind === "stop");
        return <li key={x.id} className={stops.length ? "stop" : ""}>
          <p className="small">{CHANNELS[x.channel]}, {x.direction === "out" ? "bank starts" : "customer starts"}, {WHO[x.by]}</p>
          <p><b>{x.label}</b></p>
          {stops.map((f) => <div className="finding" key={f.rule}>
            <p><b>{f.title}.</b> {f.why} <span className="small">{f.source}</span></p>
            {f.fixes.map((fix) => <div key={fix.id}><button className="main" onClick={() => onChange(applyFix(deal, fix.id, x.id), `${deal.name}: ${fix.label}`)}>{fix.label}</button><p className="small">{fix.note}</p></div>)}
          </div>)}
          <button className="link" onClick={() => setEdit(edit === x.id ? null : x.id)}>{edit === x.id ? "Close editor" : "Edit step"}</button>
          {edit === x.id && <StepEditor step={x} onSave={(n) => setFlow(deal.flow.map((y) => (y.id === x.id ? n : y)), `${deal.name}: step changed`)}
            onRemove={deal.flow.length > 1 ? () => setFlow(deal.flow.filter((y) => y.id !== x.id), `${deal.name}: step removed`) : undefined} />}
        </li>;
      })}
        {deal.flow.length < 12 && <li className="add"><button onClick={() => {
          const id = `n${Date.now().toString(36)}`;
          onChange({ ...deal, flow: [...deal.flow, { id, label: "New step", channel: "sms", direction: "out", by: "system", job: "notify", consent: true, disclosed: true, person: true, fallback: true }] }, `${deal.name}: step added`);
          setEdit(id);
        }}>Add a step</button></li>}
      </ol>
      {times.length > 0 && <p className="small">Before launch: {times.map((f) => `${f.title.toLowerCase()}, ${f.weeks} weeks`).join("; ")}. The start is promised for week {deal.start}.</p>}

      <div className="two inner">
        <div>
          <h3>What the region claims</h3>
          <div className="fields">
            {(["value", "now", "helped", "hours", "decision", "start"] as const).map((k) => <label key={k}>{LIMITS[k][2]}{k === "value" ? ", $" : k === "now" || k === "helped" ? ", %" : ""}
              <input inputMode="decimal" value={draft[k] ?? String(deal[k])} onChange={(e) => field(k, e.target.value)} onBlur={() => leave(k)} /></label>)}
            <label>Deal name<input key={deal.name} defaultValue={deal.name} maxLength={80} onBlur={(e) => {
              const n = e.target.value.trim();
              if (n && n !== deal.name) onChange({ ...deal, name: n }, `Renamed to ${n}`); else e.target.value = deal.name;
            }} /></label>
            <label>Market<select value={deal.market} onChange={(e) => onChange({ ...deal, market: e.target.value as Deal["market"] }, `${deal.name}, market ${e.target.value}`)}>{["US", "UK", "EU", "Other"].map((m) => <option key={m}>{m}</option>)}</select></label>
          </div>
          {Object.keys(draft).filter(fault).map((k) => <p key={k} className="error" role="alert">{fault(k)}</p>)}
          {FACTS.map(([k, n]) => <label key={k} className="check"><input type="checkbox" checked={deal[k]} onChange={(e) => onChange({ ...deal, [k]: e.target.checked }, `${deal.name}: ${n}, ${e.target.checked ? "confirmed" : "not confirmed"}`)} />{n[0].toUpperCase() + n.slice(1)}</label>)}
          <p className="small">{s.worth > 0 ? `${usd(deal.value)} × (${deal.helped}% − ${deal.now}%) × ${s.facts}/3 = ${usd(s.worth)} a year` : "Adds $0 as it stands."}</p>
        </div>
        <div>
          {!inPlan && <><h3>What would get it into the plan</h3>
            {ways.length ? <ul className="ways">{ways.map((w) => <li key={w.kind + w.text}><p>{w.text}. {w.enters ? <b>It gets in{w.out.length ? ` and pushes out ${w.out.map(name).join(" and ")}` : " and pushes nothing out"}.</b> : <b>It would then add {usd(w.worth)}, not yet enough to get in.</b>}</p>
              <button onClick={() => take(w)}>{w.kind === "redraw" ? "Redraw it this way" : "Try it"}</button></li>)}</ul>
              : <p>{s.state === "late" ? "Nothing. The decision falls this week. Move the decision week if the bank moves it." : "No single change is enough. Let the rep run the play."}</p>}</>}
          <h3>Answer the region</h3>
          <div className="btns"><button onClick={write} disabled={waiting}>{waiting ? "Writing…" : "Write the reply"}</button>
            <button onClick={() => save("sales-play.md", salesPlay(deal, rules))}>Download the sales play</button></div>
          {reply && <div className="reply">
            {reply.of !== JSON.stringify(facts) && <p className="error">The plan changed since this was written. Write it again.</p>}
            {reply.text && <pre>{reply.text}</pre>}<p className="small">{reply.note}</p></div>}
        </div>
      </div>
      <button className="link" onClick={onDelete} disabled={deals.length < 2}>Remove this deal</button>
    </section>
  );
}
