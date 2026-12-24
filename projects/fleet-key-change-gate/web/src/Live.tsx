import { useState } from "react";
import { Returns, Sending } from "./Charts";
import type { Act } from "./api";
import { type Action, canAct, clock, duration, look, measures, possible } from "./logic";
import type { Fleet, Gap, Sensor } from "./types";

export const buttons: Record<Exclude<Action, "wake" | "give">, { text: string; call: string; body?: Record<string, string> }> = {
  "apply-unsafe": { text: "Apply the plan as written", call: "apply", body: { plan: "rename-ingest-users" } },
  codes: { text: "Send enrolment codes", call: "codes" },
  stop: { text: "Stop the gateway for 20 seconds", call: "stop-gateway" },
  add: { text: "Add the new keys", call: "apply", body: { plan: "safe-step-1-add" } },
  remove: { text: "Remove old keys", call: "apply", body: { plan: "safe-step-2-remove" } },
  reset: { text: "Reset the fleet", call: "reset" },
};

const phases: Record<Fleet["phase"], string> = {
  starting: "The fleet is starting.",
  healthy: "Healthy.",
  "cut off": "The plan was applied as written. The old keys are gone.",
  recovering: "Recovery is running.",
  "two keys": "Every changed sensor has two valid keys. Nothing is cut off.",
  "changed safely": "The old keys are removed. The tool looks once more in a few seconds.",
  resetting: "The fleet goes back to healthy. The next run starts only when every sensor sends.",
};

const looks = { ok: ["●", "sending"], asleep: ["z", "asleep"], quiet: ["○", "nothing heard"], refused: ["✕", "refused with 401"] } as const;

export function Live({ fleet, you, busy, act }: { fleet: Fleet; you: string; busy: boolean; act: Act }) {
  const [picked, setPicked] = useState<string | null>(null);
  const can = possible(fleet);
  const mine = canAct(fleet, you) && !busy;
  const press = (a: keyof typeof buttons, main = false) => (
    <button className={main && can.has(a) ? "main" : ""} disabled={!mine || !can.has(a)} onClick={() => void act(buttons[a].call, buttons[a].body)}>{buttons[a].text}</button>
  );
  const run = fleet.run;
  const chosen = fleet.sensors.find((s) => s.name === picked) ?? null;
  // Sensors that need a hand come first. The others only have to wait for a check-in.
  const inTheWay = (fleet.refusal?.sensors ?? []).map((b) => ({ b, s: fleet.sensors.find((x) => x.name === b.sensor) }));
  const stuck = inTheWay.filter(({ s }) => s && (!s.uses_new || s.can_wake)).slice(0, 6);
  const waiting = inTheWay.length - stuck.length;
  const blocked = new Set(fleet.refusal?.sensors.map((s) => s.sensor));
  const firing = fleet.alerts.filter((a) => a.state === "firing");

  return (
    <section id="live">
      <h2>The live fleet</h2>
      <p>60 small programs at 8 invented customers send signed evidence to a real gateway in this container. <b id="phase">{phases[fleet.phase]}</b></p>
      <div className="lanes">
        <div className="lane">
          <h3>As the plan says</h3>
          <div className="row">{press("apply-unsafe", true)}{press("codes", true)}{press("stop")}</div>
          {fleet.phase === "recovering" && <p className="muted small">Enrolment codes still to send: {fleet.codes_left}</p>}
        </div>
        <div className="lane">
          <h3>In the safe order</h3>
          <div className="row">{press("add", true)}{press("remove", true)}</div>
          <p className="muted small">The harmless plan runs here too:{" "}
            <button className="link" disabled={!mine || fleet.phase !== "healthy"} onClick={() => void act("apply", { plan: "tag-ingest-users" })}>apply the tag change</button></p>
        </div>
      </div>

      {fleet.refusal && (
        <div className="verdict v-refuse" id="refusal" role="status">
          <span className="mark-refuse"><b aria-hidden>✕</b> Refused</span>
          <p>{fleet.refusal.sentence}</p>
          <ul>
            {stuck.map(({ b, s }) => (
              <li key={b.sensor}><b>{b.sensor}</b>, {b.customer}. {b.reason} {s && <Help s={s} mine={mine && can.has("wake")} act={act} />}</li>
            ))}
            {waiting > 0 && <li>{waiting} more {waiting === 1 ? "has" : "have"} taken the new key, but the old one was used a moment ago. They only have to wait.</li>}
          </ul>
        </div>
      )}

      <div className="two even">
        <div>
          <h3>What the cluster says</h3>
          <ul className="plain" id="services">
            {fleet.services.map((s) => (
              <li key={s.name}><span className={s.ok ? "good" : "bad"}>{s.ok ? "✓" : "✕"}</span> {s.name} <span className="muted">{s.ok ? `${s.detail}, ${s.ms} ms` : "does not answer"}</span></li>
            ))}
          </ul>
        </div>
        <div>
          <h3>What the field says</h3>
          <ul className="plain" id="field">
            {(["ok", "asleep", "quiet", "refused"] as const).map((k) => {
              const n = fleet.sensors.filter((s) => look(s) === k).length;
              return n > 0 && <li key={k}><span className={`l-${k}`}>{looks[k][0]}</span> {n} {n === 1 ? "sensor" : "sensors"} {looks[k][1]}</li>;
            })}
          </ul>
          <h4>Alerts firing in Prometheus: {firing.length}</h4>
          <ul className="plain" id="alerts">
            {firing.slice(0, 4).map((a) => <li key={a.name + a.sensor + a.summary}><span className="warn">▲</span> <b>{a.name}</b> {a.sensor} <span className="muted">since {clock(a.since)} UTC. {a.summary}</span></li>)}
            {firing.length > 4 && <li className="muted">and {firing.length - 4} more</li>}
          </ul>
        </div>
      </div>

      <Sending history={fleet.history} total={fleet.strip.total} marks={(run?.events ?? []).map((e) => ({ at: e.at, text: e.text }))} />

      <div className="two even">
        <div>
          <h3>Sensors by customer</h3>
          <p className="muted small">Press a sensor for its keys, its spool and its last records.</p>
          {[...new Set(fleet.sensors.map((s) => s.customer))].map((c) => (
            <div key={c} className="group">
              <h4>{c}</h4>
              <div className="cells">
                {fleet.sensors.filter((s) => s.customer === c).map((s) => (
                  <button key={s.name} className={`cell l-${look(s)}${blocked.has(s.name) ? " blocked" : ""}`} aria-pressed={picked === s.name}
                    aria-label={`${s.name}: ${looks[look(s)][1]}`} title={`${s.name}: ${looks[look(s)][1]}`} onClick={() => setPicked(picked === s.name ? null : s.name)}>
                    {looks[look(s)][0]}
                  </button>
                ))}
              </div>
            </div>
          ))}
          <p className="legend">{(["ok", "asleep", "quiet", "refused"] as const).map((k) => <span key={k}><span className={`l-${k}`}>{looks[k][0]}</span> {looks[k][1]} </span>)}</p>
        </div>
        <div>
          {chosen ? <Detail s={chosen} mine={mine && can.has("wake")} act={act} /> : <Events fleet={fleet} />}
        </div>
      </div>

      <Ledger gaps={fleet.ledger} />
      <Numbers fleet={fleet} />
    </section>
  );
}

function Help({ s, mine, act }: { s: Sensor; mine: boolean; act: Act }) {
  if (s.can_wake) return <button disabled={!mine} onClick={() => void act("wake", { sensor: s.name })}>Wake it</button>;
  if (s.uses_new) return <span className="good">✓ has sent with the new key</span>;
  if (s.manual) return <button disabled={!mine} onClick={() => void act("give-key", { sensor: s.name })}>Give it the key by hand</button>;
  return null;
}

function Detail({ s, mine, act }: { s: Sensor; mine: boolean; act: Act }) {
  const [records, setRecords] = useState<{ of: string; text: string } | null>(null);
  const load = async () => {
    const res = await fetch(`/api/records/${s.name}`);
    const body: unknown = await res.json();
    setRecords({ of: s.name, text: JSON.stringify(body, null, 1) });
  };
  return (
    <div id="sensor">
      <h3>{s.name}, {s.customer}</h3>
      {s.note && <p className="note">{s.note}</p>}
      <dl>
        <dt>The sensor says</dt><dd>{s.says}</dd>
        <dt>The gateway says</dt><dd>{s.gateway_says}</dd>
        <dt>Spool in use</dt><dd><progress max={100} value={s.spool_percent} aria-label="Spool in use" /> {s.spool_percent} %</dd>
        <dt>Newest evidence</dt><dd>{duration(s.delay_ms)} old</dd>
        <dt>Records</dt><dd>{s.received} received, {s.late} late, {s.missing} missing, {s.lost} lost</dd>
        {s.keys.map((k) => <Key key={k.id} id={k.id} isNew={k.new} ago={k.last_used_ago_ms} />)}
      </dl>
      <div className="row">{s.keys.length > 1 && <Help s={s} mine={mine} act={act} />}<button onClick={() => void load()}>Show its last records</button></div>
      {records?.of === s.name && <pre>{records.text}</pre>}
    </div>
  );
}

function Key({ id, isNew, ago }: { id: string; isNew: boolean; ago: number | null }) {
  return <><dt>{isNew ? "New key" : "First key"}</dt><dd><code>{id}</code> {ago === null ? "never used" : `last used ${duration(ago)} ago`}</dd></>;
}

function Events({ fleet }: { fleet: Fleet }) {
  const events = fleet.run?.events ?? [];
  return <>
    <h3>What happened</h3>
    {events.length === 0 ? <p className="muted">Nothing yet. The list fills when somebody changes the keys.</p> : (
      <ol className="events">{events.map((e) => <li key={e.at + e.text} className={e.bad ? "bad-line" : ""}><time>{clock(e.at)}</time> {e.text}</li>)}</ol>
    )}
  </>;
}

const states = { open: "bad", draining: "warn", "late, complete": "good", lost: "bad" } as const;

function Ledger({ gaps }: { gaps: Gap[] }) {
  const [all, setAll] = useState(false);
  const lost = gaps.flatMap((g) => g.lost);
  const shown = all ? gaps : gaps.slice(0, 8);
  return (
    <div id="ledger">
      <h3>Evidence ledger</h3>
      <p>Every record carries a running number. A gap closes only when the records themselves arrive, or when the sensor says that its spool threw them away.</p>
      {lost.length > 0 && <>
        <h4>Lost for good</h4>
        <div className="scroll"><table>
          <thead><tr><th>Customer</th><th>Sensor</th><th>Log</th><th>From (UTC)</th><th>To (UTC)</th><th className="num">Records</th><th>Numbers</th></tr></thead>
          <tbody>{lost.map((l) => <tr key={l.sensor + l.stream + l.from_seq}><td>{l.customer}</td><td>{l.sensor}</td><td>{l.stream}</td><td>{clock(l.from)}</td><td>{clock(l.to)}</td><td className="num">{l.records}</td><td>{l.from_seq} to {l.to_seq}</td></tr>)}</tbody>
        </table></div>
      </>}
      {gaps.length === 0 ? <p className="good-line"><span className="good">✓</span> No gap. Every record that was sent has arrived in time.</p> : <>
        <h4>Gaps by sensor</h4>
        <div className="scroll"><table>
          <thead><tr><th>Sensor</th><th>Customer</th><th>State</th><th>Logs</th><th>Missing from (UTC)</th><th>Settled (UTC)</th><th className="num">Late</th><th className="num">Lost</th></tr></thead>
          <tbody>{shown.map((g) => (
            <tr key={g.sensor + g.from}><td>{g.sensor}</td><td>{g.customer}</td><td className="nowrap"><span className={states[g.state]}>●</span> {g.state}</td><td>{g.logs.join(", ")}</td>
              <td>{clock(g.from)}</td><td>{g.closed_at ? clock(g.closed_at) : "not yet"}</td><td className="num">{g.late_records}</td><td className="num">{g.lost_records}</td></tr>
          ))}</tbody>
        </table></div>
        {gaps.length > 8 && <button onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${gaps.length}`}</button>}
      </>}
    </div>
  );
}

function Numbers({ fleet }: { fleet: Fleet }) {
  const runs = (["as written", "two applies"] as const).map((k) => (fleet.run?.kind === k ? fleet.run : fleet.last[k]));
  const back = fleet.run && fleet.run.returns.length > 0 ? fleet.run : fleet.last["as written"];
  return (
    <div className="two even" id="numbers">
      <div>
        <h3>Measured in the last runs</h3>
        <div className="scroll"><table>
          <thead><tr><th></th><th>As written</th><th>Two applies</th></tr></thead>
          <tbody>{measures.map((m) => <tr key={m.name}><td>{m.name}</td>{runs.map((r, i) => <td key={i}>{r ? m.of(r) : <span className="muted">not run yet</span>}</td>)}</tr>)}</tbody>
        </table></div>
      </div>
      <div>
        {back && <Returns returns={back.returns} throttled={back.throttled} />}
        <h3>Memory of each process</h3>
        <div className="scroll"><table>
          <tbody>{fleet.processes.map((p) => <tr key={p.name}><td>{p.name}</td><td className="num">{p.running ? `${Math.round(p.mb)} MB` : "stopped"}</td><td className="muted">{p.restarts > 0 ? `started again ${p.restarts}×` : ""}</td></tr>)}</tbody>
        </table></div>
      </div>
    </div>
  );
}
