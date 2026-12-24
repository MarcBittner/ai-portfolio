import { useState } from "react";
import type { Finding } from "./types";
import { hours, place, usd, when } from "./view";

const LANES = [["ordered", "Ordered"], ["billed", "Billed"], ["record", "Clock record"], ["result", "Result"]] as const;
const RESULT: Record<string, string> = { ok: "Pay", hold: "Hold", open: "Open" };
const APPROVE = ["overtime", "not_ordered", "over_headcount"];

export default function Detail({ f, busy, error, decide }: { f: Finding; busy: boolean; error: string; decide: (a: object) => void }) {
  const first = f.windows[0] ?? ["", ""], last = f.windows[f.windows.length - 1] ?? ["", ""];
  const card = f.reason === "unqualified";
  const proof = f.reason === "unproven" || f.reason === "not_worked";
  const [from, setFrom] = useState(card ? first[0].slice(0, 10) : first[0].replace(" ", "T"));
  const [to, setTo] = useState(card ? `${Number(first[0].slice(0, 4)) + 2}${first[0].slice(4, 10)}`.replace("02-29", "02-28") : last[1].replace(" ", "T"));
  const [credential, setCredential] = useState(f.missing[0] ?? "");
  const [reference, setReference] = useState("");
  const send = (kind: string, more: object = {}) => decide({ kind, line: f.line, reference, reason: f.reason, ...more });
  const type = card ? "date" : "datetime-local";
  const L = f.lanes;
  return (
    <>
      <div className="row between"><h2>{f.title}</h2><b className="big">{f.kind === "gap" ? hours(f.minutes) : usd(f.cents)}</b></div>
      <p>{f.text}</p>
      <div className="lanes">
        {LANES.map(([k, name]) => <div className="lane" key={k}><span>{name}</span><div className="track">
          {L[k].map(([a, b, s], i) => <i key={i} className={`bar ${s === "ok" || s === "hold" || s === "open" || k !== "result" ? s : "no"}`}
            style={place(a, b, L.from, L.to)} title={`${name}: ${when(a)} to ${when(b)}`}>
            {k === "result" ? RESULT[s] ?? "Dispute" : s === "elsewhere" ? "Other post" : s === "unproven" ? "No clock-out" : ""}</i>)}
        </div></div>)}
        <div className="lane ends"><span /><div><span>{when(L.from)}</span><span>{when(L.to)}</span></div></div>
      </div>
      <dl className="facts">{f.facts.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      {f.kind === "gap" ? <p className="small">Nothing to approve here. {f.critical ? "The credit is taken off, and the letter names the gap." : "The letter names the gap."}</p>
        : <form className="act" onSubmit={(e) => e.preventDefault()}>
          <h3>Your decision</h3>
          <div className="fields">
            {card && f.missing.length > 1 && <label>Credential<select value={credential} onChange={(e) => setCredential(e.target.value)}>
              {f.missing.map((x) => <option key={x}>{x}</option>)}</select></label>}
            {(proof || card) && <>
              <label>{card ? "Valid from" : "Proven from"}<input type={type} value={from} onChange={(e) => setFrom(e.target.value)} /></label>
              <label>{card ? "Valid to" : "Proven to"}<input type={type} value={to} onChange={(e) => setTo(e.target.value)} /></label></>}
            <label className="wide">What it rests on<input value={reference} maxLength={80} onChange={(e) => setReference(e.target.value)}
              placeholder={proof ? "for example: supervisor sign-in sheet" : card ? "for example: renewal letter" : "for example: my email of Friday"} /></label>
          </div>
          {error && <p className="error" role="alert">{error}</p>}
          <div className="row">
            {proof && <button className="main" disabled={busy} onClick={() => send("proof", { from, to })}>Accept proof</button>}
            {f.reason === "unproven" && <button disabled={busy} onClick={() => send("no_proof")}>No proof came</button>}
            {card && <button className="main" disabled={busy} onClick={() => send("credential", { credential, from, to })}>Add valid credential</button>}
            {APPROVE.includes(f.reason) && <button className="main" disabled={busy} onClick={() => send("approve")}>I approved this</button>}
            {f.kind === "dispute" && <button disabled={busy} onClick={() => send("pay_anyway")}>Pay it anyway</button>}
          </div>
        </form>}
    </>
  );
}
