import { useEffect, useState } from "react";
import type { Call } from "./types";
import { STATUS, arrow, clock, group, lines, seenBy } from "./view";

export function Tag({ owner, status, name }: { owner: string; status: Call["verdict"]["status"]; name: string }) {
  return <span className={`tag ${status} ${owner}`}>{name}</span>;
}

export function CopyText({ label, text }: { label: string; text: string }) {
  const [told, setTold] = useState("");
  useEffect(() => setTold(""), [text]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setTold("Copied");
    } catch {
      setTold("Your browser does not allow copying. Select the text below.");
    }
  };
  return (
    <details className="paper">
      <summary>{label}</summary>
      <p><button type="button" onClick={copy}>Copy this text</button> <span role="status">{told}</span></p>
      <pre tabIndex={0}>{text}</pre>
    </details>
  );
}

const LANES = ["Carrier", "Firewall", "SBC", "Connect"];

function Ladder({ call }: { call: Call }) {
  const groups = group(call.ladder);
  const marked = new Set(call.verdict.mark);
  const firstMarked = groups.find((g) => g.rows.some((r) => marked.has(r.id)));
  const [openKey, setOpenKey] = useState("");
  const open = groups.find((g) => g.key === openKey) ?? firstMarked ?? groups[0];
  return (
    <section className="ladder-box" aria-label="The call, message by message">
      <div>
        <h3>The call, message by message</h3>
        <p className="quiet">
          {call.clock
            ? `Both captures are on one time line. The outside clock was ${Math.abs(call.clock.offset).toFixed(2)} s ${call.clock.offset < 0 ? "ahead" : "behind"} and has been corrected.`
            : `Only the ${call.seen.sbc ? "SBC" : "outside"} capture holds this call. The dotted part of each line was not recorded.`}{" "}
          Times count from the first message. Press a line to read it.
        </p>
        <div className="lanes" aria-hidden="true"><span /><div>{LANES.map((l, n) => <b key={l} style={{ left: `${(n * 100) / 3}%` }}>{l}</b>)}</div></div>
        <ol className="ladder">
          {groups.map((g) => {
            const r = g.first;
            const seen = seenBy(call, r);
            const a = arrow(r, seen);
            const low = Math.min(a.from, a.to) / 3;
            const wide = Math.abs(a.to - a.from) / 3;
            const hit = g.rows.some((x) => marked.has(x.id));
            const last = g.rows[g.rows.length - 1];
            const count = g.rows.length > 1 ? ` ${g.rows.length} times, until ${clock(last.t)}` : "";
            const gone = r.leg === "audio" && !r.outside && !r.sbc;
            return (
              <li key={g.key}>
                <button type="button" aria-pressed={g === open} onClick={() => setOpenKey(g.key)}
                  className={`${hit ? "hit" : ""} ${r.leg} ${a.stopped ? "stopped" : ""} ${gone ? "gone" : ""}`}>
                  <time>{clock(r.t)}</time>
                  <span className="track">
                    {!a.known && <i className="dots" style={{ left: 0, width: "33.3%" }} />}
                    {!a.known && seen.outside && <i className="dots" style={{ left: "33.3%", width: "33.3%" }} />}
                    <i className={`arrow ${a.to > a.from ? "right" : "left"}`} style={{ left: `${low * 100}%`, width: `${wide * 100}%` }} />
                    {a.stopped && <em aria-hidden="true">✕</em>}
                    <span className="what">{r.label}{count}{a.stopped ? ", stopped at the firewall" : ""}{gone ? ": none" : ""}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      </div>
      {open && (
        <div className="message" aria-live="polite">
          <h3>{open.first.label}{open.rows.length > 1 ? `, ${open.rows.length} times` : ""}</h3>
          {open.first.leg === "audio" ? <AudioFacts call={call} way={open.first.in ? "in" : "out"} /> : (
            <>
              <p className="quiet">{open.first.src} to {open.first.dst}<br />{open.first.at}</p>
              {open.rows.length > 1 && <p className="quiet">Sent, counted from the first message: {open.rows.map((r) => clock(r.t)).join(", ")}</p>}
              <pre tabIndex={0}>{lines(open.first.raw, call.verdict.header).map((l, n) => <span key={n} className={l.hit ? "mark" : ""}>{l.text + "\n"}</span>)}</pre>
            </>
          )}
        </div>
      )}
    </section>
  );
}

function AudioFacts({ call, way }: { call: Call; way: "in" | "out" }) {
  const points = way === "in" ? (["outside", "sbc"] as const) : (["sbc", "outside"] as const);
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Seen</th><th>Packets</th><th>Lost</th><th>Jitter</th></tr></thead>
        <tbody>
          {points.map((p) => {
            const s = call.audio[way][p];
            return (
              <tr key={p}>
                <td>{p === "outside" ? "Outside the firewall" : "At the SBC"}</td>
                {s ? <><td>{s.packets.toLocaleString("en-US")}</td><td>{s.loss === null ? "all" : `${s.loss}%`}</td><td>{s.packets ? `${s.jitter} ms` : ""}</td></>
                  : <td colSpan={3}>not in the files</td>}
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="quiet">Counted from the sequence numbers of the RTP packets. The sample captures hold no voice.</p>
    </div>
  );
}

export function CallView({ call, actions, evidence, simulated }: { call: Call; simulated?: boolean; actions?: React.ReactNode; evidence?: React.ReactNode }) {
  const v = call.verdict;
  return (
    <>
      <section className={`verdict ${v.status} ${v.owner}`} aria-live="polite">
        <div>
          <p className="owner"><strong>{v.owner_name}</strong> <span className={`status ${v.status}`}>{STATUS[v.status]}</span></p>
          <h2>{v.title}</h2>
          <ul>{v.why.map((w) => <li key={w}>{w}</li>)}</ul>
          {v.need.length > 0 && <div className="need"><b>What would settle it</b><ul>{v.need.map((n) => <li key={n}>{n}</li>)}</ul></div>}
          {call.also.length > 0 && <p>Also found: {call.also.join(". ")}.</p>}
          <p><b>{v.status === "clean" ? "Result:" : "Repair:"}</b> {v.fix}</p>
          {actions}
        </div>
        {call.says.length > 0 && (
          <aside>
            <h3>What each system says</h3>
            <dl>{call.says.map((s) => <div key={s.who}><dt>{s.who}</dt><dd>{s.says}</dd></div>)}</dl>
          </aside>
        )}
      </section>
      {evidence}
      {simulated ? <p className="quiet">This is the call simulated with your change. Tickets and notes belong to the recorded call.</p> : <div className="papers">
        <CopyText label={call.paper.title} text={call.paper.text} />
        <CopyText label="Note for the service desk" text={call.note} />
      </div>}
      <Ladder key={call.call_id + v.rule + call.seen.outside + call.seen.sbc} call={call} />
      <section>
        <h3>What was checked</h3>
        <div className="scroll">
          <table className="checks">
            <tbody>
              {call.checks.map((c) => (
                <tr key={c.ask}><td className={`dot ${c.state}`}>{{ ok: "OK", bad: "Fault", unknown: "Not known" }[c.state]}</td><td>{c.ask}</td><td>{c.answer}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        {call.refusals.length > 0 && <details className="paper"><summary>Firewall log lines for this call</summary><pre tabIndex={0}>{call.refusals.join("\n")}</pre></details>}
      </section>
    </>
  );
}
