import { useRef, useState } from "react";
import Detail from "./Detail";
import { NumberField } from "./Fields";
import type { Advice, Assessment, Scenario } from "./types";
import { clock, decisionText, num, slaText, ticks } from "./view";

type Props = {
  s: Scenario; a: Assessment; busy: boolean; change: (c: Partial<Scenario>) => void; applyFix: (id: string) => void;
};

export default function Decide({ s, a, busy, change, applyFix }: Props) {
  const [open, setOpen] = useState<string | null>(null);
  const [copied, setCopied] = useState("");
  const detail = useRef<HTMLDivElement>(null);
  const show = (id: string) => { setOpen(id); requestAnimationFrame(() => detail.current?.scrollIntoView({ behavior: "smooth" })); };
  const blocked = a.services.find((x) => x.moved && x.findings.some((f) => f.stops));
  const chosen = a.services.find((x) => x.id === open) ?? a.services.find((x) => x.moved) ?? a.services[0];

  async function copy() {
    try {
      await navigator.clipboard.writeText(a.note);
      setCopied("Copied.");
    } catch {
      setCopied("Copying is blocked here. Select the text below.");
    }
  }

  return (
    <>
      <section className="call">
        <h2>{a.headline}</h2>
        {blocked && <p>Start here: <button className="main" onClick={() => show(blocked.id)}>See what stops {blocked.label}</button></p>}
        <Plans s={s} a={a} />
      </section>

      <section>
        <h3>What the bridge knows</h3>
        <p className="lead">Change a number and the plan is worked out again.</p>
        <div className="inputs">
        <NumberField label={`Repair at ${s.east_name} in`} unit="min" value={s.repair} min={1} max={2880} onChange={(n) => change({ repair: n! })} />
        <NumberField label="Outage running for" unit="min" value={s.elapsed} min={0} max={2880} onChange={(n) => change({ elapsed: n! })} />
        <NumberField label="Emergency change approval" unit="min" value={s.approval} min={0} max={240} onChange={(n) => change({ approval: n! })} />
        <NumberField label="Engineers on the bridge" unit="people" value={s.engineers} min={1} max={8} onChange={(n) => change({ engineers: n! })} />
        <NumberField label="Move only if it saves" unit="%" value={s.min_saving_pct} min={0} max={100} onChange={(n) => change({ min_saving_pct: n! })} />
        </div>
      </section>

      <section>
        <h3>Service by service</h3>
        <div className="scroll">
          <table className="services stack">
            <thead>
              <tr><th>Service</th><th className="n">Users at {s.east_name}</th><th className="n">Failing</th><th>Decision</th><th>Cutover</th><th>Hold if repaired before</th><th>Back in full service</th></tr>
            </thead>
            <tbody>
              {a.services.map((x) => {
                const sla = slaText(x);
                return (
                  <tr key={x.id} className={x.id === chosen.id ? "chosen" : ""}>
                    <td><button className="link" aria-pressed={x.id === chosen.id} onClick={() => show(x.id)}>{x.label}</button></td>
                    <td className="n" data-label={`Users at ${s.east_name}`}>{num(x.users)}</td>
                    <td className="n" data-label="Failing">{x.failing_pct}%</td>
                    <td data-label="Decision"><span className={`tag ${x.moved ? "go" : x.decision}`}>{decisionText(x, s.west_name)}</span>
                      {x.moved > 0 && x.left > 0 && <small>{num(x.moved)} go, {num(x.left)} stay</small>}</td>
                    <td data-label="Cutover">{x.moved ? clock(s.now, x.cutover) : "none"}</td>
                    <td data-label="Hold if repaired before">{x.break_even ? clock(s.now, x.break_even) : "none"}</td>
                    <td data-label="Back in full service">{x.back_at === null ? "now" : clock(s.now, x.back_at)}{x.back_at !== null && <small className={sla.late ? "late" : ""}>{sla.text}</small>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <div ref={detail}><Detail key={chosen.id} s={s} x={chosen} busy={busy} change={change} applyFix={applyFix} /></div>
      <Timeline s={s} a={a} />

      <section>
        <h3>If the repair estimate is wrong</h3>
        <p className="lead">Users the plan would move to {s.west_name}, for each repair time.</p>
        <div className="scroll">
          <table className="outlook">
            <thead><tr><th>Service</th>{a.outlook.map((o) => <th key={o.repair} className={`n ${o.repair === s.repair ? "now" : ""}`}>{o.repair} min</th>)}</tr></thead>
            <tbody>
              {a.services.filter((x) => x.decision !== "done").map((x) => (
                <tr key={x.id}><td>{x.label}</td>{a.outlook.map((o) => (
                  <td key={o.repair} className={`n ${o.repair === s.repair ? "now" : ""}`}>{o.moved[x.id] ? num(o.moved[x.id]) : <span className="quiet">hold</span>}</td>
                ))}</tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h3>Work note for the incident ticket</h3>
        <button onClick={copy}>Copy work note</button> <span role="status">{copied}</span>
        <pre className="note" tabIndex={0}>{a.note}</pre>
      </section>
    </>
  );
}

function Plans({ s, a }: { s: Scenario; a: Assessment }) {
  const { hold, blind, advice } = a.plans;
  const most = Math.max(hold.lost, blind.lost, advice.lost, 1);
  const rows = [
    { name: "This plan", ...advice, why: hold.lost > advice.lost ? `Saves ${num(hold.lost - advice.lost)} user-minutes against repairing in place.` : "No move beats waiting for the repair." },
    { name: `Repair ${s.east_name} in place`, ...hold, why: `Everyone who fails now keeps failing for ${s.repair} minutes.` },
    { name: "Move everything now", ...blind, why: blind.reasons.join(" ") || `Everything fits at ${s.west_name} as it stands.` },
  ];
  return (
    <div className="scroll">
      <table className="plans stack">
        <thead><tr><th>Option</th><th>User-minutes lost</th><th className="n">Without service until the repair</th><th>Why</th></tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.name} className={i === 0 ? "ours" : ""}>
              <td>{r.name}</td>
              <td data-label="User-minutes lost"><span className="bar" title={`${r.name}: ${num(r.lost)} user-minutes`}><i style={{ width: `${(100 * r.lost) / most}%` }} /></span><b>{num(r.lost)}</b></td>
              <td className="n" data-label="Without service until the repair">{num(r.without_service)}</td>
              <td className="why">{r.why}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p><small>One user without service for one minute is one user-minute.</small></p>
    </div>
  );
}

function Timeline({ s, a }: { s: Scenario; a: Assessment }) {
  const going = a.services.filter((x) => x.moved).sort((x, y) => x.cutover - y.cutover);
  if (!going.length) return null;
  const end = Math.max(s.repair, ...going.map((x) => x.queue_end ?? 0));
  const at = (m: number) => `${(100 * m) / end}%`;
  const width = (from: number, to: number) => `max(3px, ${(100 * (to - from)) / end}%)`;
  const title = (x: Advice, id: string) => x.fixes.find((f) => f.id === id)?.title ?? id;
  return (
    <section>
      <h3>Order of work</h3>
      <p className="legend"><i className="k-fix" /> Fix at {s.west_name} <i className="k-queue" /> Users signing in again <i className="k-sla" /> SLA limit</p>
      <div className="scroll">
        <div className="timeline" aria-hidden="true">
          <div className="axis"><span />
            <div>{ticks(end).map((t) => <time key={t} style={{ left: at(t) }}>{clock(s.now, t)}</time>)}</div></div>
          {going.map((x) => (
            <div className="lane" key={x.id}>
              <span>{x.label}</span>
              <div>
                {x.schedule.map((f) => (
                  <i key={f.id} className={`fix e${f.engineer % 2}`} style={{ left: at(f.start), width: width(f.start, f.end) }}
                    title={`${clock(s.now, f.start)} to ${clock(s.now, f.end)}, engineer ${f.engineer}: ${title(x, f.id)}`} />
                ))}
                <i className="queue" style={{ left: at(x.cutover), width: width(x.cutover, x.queue_end!) }}
                  title={`${num(x.moved)} users sign in again, ${clock(s.now, x.cutover)} to ${clock(s.now, x.queue_end!)}`} />
                {x.sla_in >= 0 && x.sla_in <= end && <i className="sla" style={{ left: at(x.sla_in) }} title={`SLA limit ${clock(s.now, x.sla_in)}`} />}
              </div>
            </div>
          ))}
        </div>
      </div>
      <ol className="steps">
        {going.flatMap((x) => [
          ...x.schedule.map((f) => ({ at: f.start, text: `Engineer ${f.engineer}: ${title(x, f.id)} (${f.end - f.start} min)`, who: x.label })),
          { at: x.cutover, text: `Point global DNS at ${s.west_name} for ${num(x.moved)} of ${num(x.users)} users`, who: x.label },
        ]).sort((p, q) => p.at - q.at).map((r, i) => <li key={i}><time>{clock(s.now, r.at)}</time> <b>{r.who}</b> {r.text}</li>)}
      </ol>
    </section>
  );
}
