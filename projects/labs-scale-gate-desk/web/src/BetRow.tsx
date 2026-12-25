import { useEffect, useRef, useState } from "react";
import { api, ApiError, type Bet, type Call, type Evidence, type Plan, type Reading, type Row } from "./api";
import { ASKS, DECISION, fullEvidence, missing, money, place, PROOF, strip } from "./view";

interface Props {
  bet: Bet;
  row: Row;
  plan: Plan;
  names: Map<string, string>;
  busy: boolean;
  open: boolean;
  group: string;
  onToggle: () => void;
  onCall: (c: Call) => Promise<boolean>;
  onEvidence: (update: string, e: Evidence) => Promise<boolean>;
}

const HINT = "Write it like this: 90 of the 140 target writers used it last week. Drafts went from 18 days to 11 days on 41 reports. "
  + "The head of medical writing signed for the benefit. All model calls go through the gateway.";

export function BetRow({ bet, row, plan, names, busy, open, group, onToggle, onCall, onEvidence }: Props) {
  const [text, setText] = useState(bet.update);
  const [seen, setSeen] = useState(bet.update);
  const [reading, setReading] = useState<Reading | null>(null);
  const [state, setState] = useState<"" | "reading">("");
  const [error, setError] = useState("");
  const here = useRef<HTMLDivElement>(null);
  const was = useRef(group);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  useEffect(() => {
    if (open && was.current !== group) here.current?.scrollIntoView({ block: "start" });
    was.current = group;
  }, [group, open]);
  if (seen !== bet.update) {
    setSeen(bet.update);
    setText(bet.update);
  }
  const lacks = missing(row);
  const promised = bet.call === "now";
  const where = place(row);
  const cells = strip(row, promised);

  const read = async () => {
    setState("reading");
    setError("");
    try {
      const r = await api.read(text);
      if (!alive.current) return;
      setReading(r);
      await onEvidence(text, fullEvidence(r.evidence));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The update could not be read. Try again.");
    }
    setState("");
  };

  const quote: Record<string, string | undefined> = reading?.quotes ?? {};
  const moved = plan.without_calls?.moved ?? [];
  const price = plan.without_calls ? plan.without_calls.value_k - plan.value_k : 0;

  return (
    <div ref={here} className={`row ${open ? "open" : ""}`}>
      <button className="line" aria-expanded={open} onClick={onToggle}>
        <span className="name">{bet.name}<small>{bet.process}{bet.process && ", "}{money(bet.benefit_k)} a year</small></span>
        <span className="asks"><em>Lead asks: </em>{ASKS[bet.asks]}</span>
        <span className="proof">
          {lacks.length === 0 ? <b className="ok">All five proofs</b> : <><b className="no">{5 - lacks.length} of 5.</b> Missing: {lacks.join(", ")}</>}
          {open || row.verdict === "continue" || (row.state !== "later" && row.state !== "parked") ? null : <small>{row.why}</small>}
          {promised && <b className="yours">Promised by you</b>}
        </span>
        <span className="strip" role="img" aria-label={where}>
          {cells.map((c, m) => <i key={m} className={c && `${c} ${row.hub}`} />)}
        </span>
        <span className="where">{row.state === "stopped" ? "" : where}</span>
      </button>
      {open && (
        <div className="detail">
          <div>
            <h3>Gate: {DECISION[row.verdict]}</h3>
            <p>{row.gate.why}</p>
            <ul className="checks">
              {row.gate.checks.map((c) => (
                <li key={c.key} className={c.ok ? "ok" : "no"}><b>{PROOF[c.key]}</b> {c.says}</li>
              ))}
            </ul>
            {row.why && row.why !== "Stopped by you." && <p className="why"><b>{row.state === "trial" ? "Why no build slot is held." : row.state === "parked" ? "Why it does not start." : "Why it waits."}</b> {row.why}</p>}
            {row.own_copies.length > 0 && <p className="why">It builds its own copy of {row.own_copies.map((s) => names.get(s)).join(" and ")}, because that is faster than waiting.</p>}
            <div className="actions">
              {bet.call !== "now" && <button className="main" disabled={busy} onClick={() => onCall("now")}>{row.state === "now" && row.verdict !== "continue" ? "Promise this start" : "Start it anyway"}</button>}
              {bet.call !== "stop" && row.verdict !== "stop" && <button disabled={busy} onClick={() => onCall("stop")}>Stop it</button>}
              {bet.call !== "auto" && <button disabled={busy} onClick={() => onCall("auto")}>Back to the gate's decision</button>}
            </div>
            {bet.call !== "auto" && !busy && (
              <div className="price">
                <h3>{price > 2 ? `Your decisions cost ${money(price)} this year` : "Your decisions cost nothing this year"}</h3>
                {promised && row.counted < 1 && <p>It counts for {Math.round(row.counted * 100)}% of its benefit, because the gate has not seen the proof.</p>}
                {moved.length > 0 && (
                  <div className="scroll">
                    <table>
                      <thead><tr><th>Moved</th><th>Before</th><th>Now</th><th>Benefit</th></tr></thead>
                      <tbody>
                        {moved.map((m) => (
                          <tr key={m.id}>
                            <td>{names.get(m.id)}</td><td>{place(m.before)}</td><td>{place(m.after)}</td>
                            <td className="num">{m.after.value_k - m.before.value_k > 0 ? "+" : ""}{money(m.after.value_k - m.before.value_k)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </div>
          <div>
            <label htmlFor={`u-${bet.id}`}><h3>The lead's update</h3></label>
            <p>Change a number, or paste a new update. Only what it says word for word counts as evidence.</p>
            <textarea id={`u-${bet.id}`} rows={8} maxLength={4000} value={text} placeholder={HINT} onChange={(e) => setText(e.target.value)} />
            <button className="main" disabled={busy || state === "reading" || !text.trim()} onClick={read}>
              {state === "reading" ? "Reading" : "Read the update"}
            </button>
            {error && <p role="alert" className="error">{error}</p>}
            {reading && (
              <div className="reading">
                <p><b className={`source ${reading.source}`}>{reading.source === "model" ? "Model" : "Rules"}</b> {reading.note}</p>
                <ul>
                  {Object.entries(quote).map(([k, q]) => <li key={k}><b>{({ owner: "Owner", used: "Use", works: "Result", gateway: "Gateway" } as Record<string, string>)[k]}</b> <q>{q}</q></li>)}
                  {reading.dropped.map((d) => <li key={d} className="no">Not counted. {d}</li>)}
                </ul>
                {Object.keys(quote).length === 0 && <p>No evidence was found. {HINT}</p>}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
