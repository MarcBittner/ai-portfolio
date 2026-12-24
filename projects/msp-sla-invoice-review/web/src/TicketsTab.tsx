import { useRef, useState } from "react";
import Ruling from "./Ruling";
import type { Result, Segment, Ticket } from "./types";
import { NAMES, runsOutAt, span, telling } from "./view";

interface Props { picked: string; setPicked: (id: string) => void; result: Result; accept: (id: string, note: string) => void; withdraw: (id: string) => void }

export default function TicketsTab({ result, accept, withdraw, picked, setPicked }: Props) {
  const weakest = result.weakest[0];
  const [reason, setReason] = useState("");
  const detail = useRef<HTMLDivElement>(null);
  const decide = (act: Props["accept"]) => (id: string, note: string) => { setPicked(open?.ticket ?? ""); act(id, note); };
  const reasons = [...new Map(result.tickets.map((t) => [t.reason.kind, t.reason.label]))];
  const filter = reasons.some(([k]) => k === reason) ? reason : "";
  const rows = result.tickets.filter((t) => !filter || t.reason.kind === filter);
  const open = result.tickets.find((t) => t.ticket === (picked || weakest?.ticket)) ?? result.tickets[0];
  const pick = (id: string) => {
    setPicked(id);
    if (window.matchMedia("(max-width: 1000px)").matches) setTimeout(() => detail.current?.scrollIntoView({ block: "start" }));
  };
  if (!open) return <section><p>The provider's report and the contract's clock agree on every ticket.</p></section>;
  return (
    <section className="split">
      <div>
        <div className="bar">
          <h3>Where the report and the contract disagree</h3>
          <label>Reason{" "}
            <select value={filter} onChange={(e) => setReason(e.target.value)}>
              <option value="">All reasons</option>
              {reasons.map(([k, label]) => <option key={k} value={k}>{label}</option>)}
            </select>
          </label>
        </div>
        <div className="scroll">
          <table className="cards">
            <thead><tr><th>Ticket</th><th>Reported</th><th>By contract</th><th>Why</th></tr></thead>
            <tbody>
              {rows.map((t) => {
                const { part } = telling(t);
                return (
                  <tr key={t.ticket} className={t.ticket === open.ticket ? "on" : ""} onClick={() => pick(t.ticket)}>
                    <td><button className="link" onClick={() => pick(t.ticket)}>{t.ticket}</button> {t.summary}</td>
                    <td data-name="Reported">{NAMES[part.reported]}</td>
                    <td data-name="By contract"><Verdict result={part.result} /></td>
                    <td data-name="Why">{t.reason.label}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {result.harmless > 0 && (
          <p className="muted">{result.harmless} more tickets break a clock rule but end with the result the provider reported, so they are not listed.</p>
        )}
      </div>
      <div ref={detail} className="detail"><Detail t={open} first={open.ticket === weakest?.ticket} accept={decide(accept)} withdraw={(id) => decide(withdraw)(id, "")} /></div>
    </section>
  );
}

const Verdict = ({ result }: { result: string }) => <b className={`tag ${result}`}>{NAMES[result]}</b>;

function Detail({ t, first, accept, withdraw }: { t: Ticket; first: boolean } & Pick<Props, "accept" | "withdraw">) {
  const { name, part } = telling(t);
  const over = part.used - part.target;
  const strip = t.timeline.filter((s) => s.minutes > 0);
  return (
    <>
      {first && <p className="first">Weakest point in your case. Expect the provider to argue this one first.</p>}
      <h3>{t.ticket}: {t.summary}</h3>
      <p className="muted">{t.priority}, opened {t.opened} by {t.requester}</p>
      <p className="sum">
        {name}: <b>{span(part.used)}</b>{part === t.resolution && !part.end ? " so far" : ""} against {span(part.target)}.{" "}
        {over > 0 ? `${span(over)} over.` : `${span(-over)} to spare.`} <Verdict result={part.result} />
      </p>
      <Strips segments={strip} target={t.resolution.target} around={t.around_the_clock} from={t.clock_from} />
      <ul className="findings">
        {t.findings.map((f) => (
          <li key={f.id}>
            <p><b>{f.text}</b> {f.to && <span className="muted">{f.from} to {f.to}{f.minutes ? `, ${span(f.minutes)}` : ""}</span>}</p>
            <p>Contract: {f.clause}.</p>
            {f.can_accept && !f.accepted && (
              <p className="muted">{f.decisive ? "Accepting this alone changes the ticket's result." : "Accepting this alone does not change the ticket's result."}</p>
            )}
            <Ruling key={f.id} point={f} accept={accept} withdraw={withdraw} button="Accept the evidence" hint="Such as a call record" />
          </li>
        ))}
      </ul>
      <details>
        <summary>Every step of the clock</summary>
        <div className="scroll">
          <table>
            <thead><tr><th>From</th><th>To</th><th>Status</th><th>Time</th><th>Clock</th></tr></thead>
            <tbody>{t.timeline.map((s, i) => (
              <tr key={i}><td>{s.from}</td><td>{s.to}</td><td>{s.status}</td><td>{span(s.minutes)}</td><td>{word(s)}</td></tr>
            ))}</tbody>
          </table>
        </div>
      </details>
    </>
  );
}

const word = (s: Segment) => (!s.runs ? "Stopped" : s.kind ? "Runs, wrongly paused" : "Runs");

function Strips({ segments, target, around, from }: { segments: Segment[]; target: number; around: boolean; from: string }) {
  if (!segments.length) return null;
  const mark = runsOutAt(segments, target);
  const paused = segments.some((s) => s.kind);
  const row = (name: string, look: (s: Segment) => string) => (
    <div className="strip">
      <span>{name}</span>
      <div>
        {segments.map((s, i) => (
          <i key={i} className={look(s)} style={{ flexGrow: s.minutes }} title={`${s.from} to ${s.to}: ${s.status}, ${span(s.minutes)}`} />
        ))}
      </div>
    </div>
  );
  return (
    <div className="strips">
      {paused && row("Provider's clock", (s) => (s.provider_runs ? "runs" : "stops"))}
      <div className="marked">
        {row("Contract's clock", (s) => (!s.runs ? "stops" : s.kind ? "wrong" : "runs"))}
        {mark !== null && <div className="track"><div className={mark > 60 ? "limit left" : "limit"} style={{ left: `${mark}%` }}><span>{span(target)} target runs out</span></div></div>}
      </div>
      <p className="legend">
        <i className="runs" /> runs <i className="stops" /> stopped {paused && <><i className="wrong" /> paused against the contract</>}
        <span>{around ? "Every hour" : "Support hours only"}, from {from}</span>
      </p>
    </div>
  );
}
