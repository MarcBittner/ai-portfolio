import { useEffect, useState } from "react";
import { call } from "./api";
import type { Alarm, Row, ThingEvent } from "./types";
import { nextDay } from "./view";

const DAYS = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"];
const STATUS: Record<string, string> = {
  WAITING: "sent, waiting for the device",
  ARRIVED: "arrived, the device reports the same content",
  NOT_STORED: "confirmed by the device but not stored",
  NO_ANSWER: "no answer from the device",
  REPLACED: "replaced by a newer version",
};

interface Props {
  row: Row;
  evening: string;
  bench: { powered: boolean; toLose: number } | undefined;
  busy: boolean;
  act: (work: () => Promise<unknown>) => Promise<boolean>;
}

export default function Detail({ row, evening, bench, busy, act }: Props) {
  const [events, setEvents] = useState<ThingEvent[]>([]);
  const path = `/api/things/${row.thing}`;

  useEffect(() => {
    let current = true;
    call<ThingEvent[]>("GET", `${path}/events`).then((e) => current && setEvents(e), () => undefined);
    return () => { current = false; };
  }, [path, row, bench?.powered]);

  const waiting = row.delivery?.status === "WAITING";
  const chosen = row.options.find((o) => o.repair === row.repair);

  return (
    <section className="detail" aria-label={`Device ${row.thing}`}>
      <h2>{row.place} <small>{row.thing}, firmware {row.firmware}, {row.zone}, {row.online ? "online" : "offline"}</small></h2>
      {row.rings.length === 0 && <p className="say">No wake-up is due that morning.</p>}
      {row.rings.map((r) => <p key={r.alarmId} className={`say ${r.verdict}`}>Alarm {r.alarmId} {r.words}.{r.covered && (r.verdict === "UNWANTED" ? " The customer gets a warning before bed." : " The phone stands in.")}</p>)}
      {row.rings.map((r) => {
        const set = row.alarms.find((a) => a.id === r.alarmId)?.time;
        return r.promised && set && set !== r.promised && <p key={r.alarmId}>The customer set {set}. The clocks skip that time this morning, so {r.promised} is right.</p>;
      })}
      {row.causes.map((c) => <p key={c}>{c}</p>)}
      {row.state !== "WRONG" && row.state !== "COVERED" && row.docVersion !== row.heldVersion && <p>The device is behind the cloud, but the difference does not touch this morning. It can wait.</p>}

      <h3>Sent and held</h3>
      <div className="scroll">
        <table>
          <thead><tr><th></th><th>Cloud sent</th><th>Device holds</th></tr></thead>
          <tbody>{row.compare.map((l) => <tr key={l.what} className={l.same ? "" : "differs"}><th>{l.what}</th><td>{l.sent}</td><td>{l.held}</td></tr>)}</tbody>
        </table>
      </div>

      {row.options.length > 0 && row.state === "WRONG" && (
        <>
          <h3>Repairs tried on a copy of this device</h3>
          <ol className="options">{row.options.map((o) => <li key={o.repair} className={o.works ? "works" : ""}><b>{o.label}: {o.works ? "works" : "no"}.</b> {o.why}</li>)}</ol>
          {chosen
            ? <button className="primary" disabled={busy || waiting} onClick={() => void act(() => call("POST", `${path}/repair`, { evening, repair: chosen.repair, version: row.docVersion }))}>{chosen.label}</button>
            : <p className="say LATE">No repair is left. Someone has to call this customer.</p>}
        </>
      )}
      {row.delivery && <p aria-live="polite">Version {row.delivery.version}: {STATUS[row.delivery.status]}{row.delivery.attempts > 1 ? `, attempt ${row.delivery.attempts}` : ""}.</p>}

      <h3>Cause a fault in the bedroom</h3>
      <div className="buttons">
        <button disabled={busy} onClick={() => void act(() => call("POST", `${path}/power`, { on: !bench?.powered }))}>{bench?.powered ? "Unplug device" : "Plug in device"}</button>
        <button disabled={busy || !bench?.powered} onClick={() => void act(() => call("POST", `${path}/lose-next`))}>Lose next message</button>
        {(bench?.toLose ?? 0) > 0 && <span>Will lose {bench?.toLose}.</span>}
      </div>

      <AlarmForm row={row} evening={evening} busy={busy} save={(alarms, version) => act(() => call("PUT", `${path}/alarms`, { evening, alarms, version }))} />

      <h3>What happened</h3>
      {events.length === 0 ? <p>Nothing yet.</p> : <ol className="events">{events.map((e, i) => <li key={i}><time>{new Date(e.at).toLocaleTimeString("en-GB")}</time> {e.text}</li>)}</ol>}
    </section>
  );
}

function AlarmForm({ row, evening, busy, save }: { row: Row; evening: string; busy: boolean; save: (alarms: Alarm[], version: number) => Promise<boolean> }) {
  const [draft, setDraft] = useState({ alarms: row.alarms, version: row.docVersion });
  const [touched, setTouched] = useState(false);
  const morning = nextDay(evening);
  const noDays = draft.alarms.some((a) => a.days.length === 0);

  // An edit that was begun keeps its version, so that the server can refuse it when someone else was faster.
  useEffect(() => {
    if (!touched) setDraft({ alarms: row.alarms, version: row.docVersion });
  }, [row, touched]);

  const change = (id: string, part: Partial<Alarm>) => {
    setTouched(true);
    setDraft((d) => ({ ...d, alarms: d.alarms.map((a) => (a.id === id ? { ...a, ...part } : a)) }));
  };
  const flip = (list: string[], item: string) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);

  return (
    <form onSubmit={(e) => { e.preventDefault(); void save(draft.alarms, draft.version).then(() => setTouched(false)); }}>
      <h3>Customer's phone app</h3>
      {draft.alarms.map((a) => (
        <fieldset key={a.id}>
          <legend>Alarm {a.id}</legend>
          <label>Time <input type="time" required value={a.time} onChange={(e) => change(a.id, { time: e.target.value })} /></label>
          <span className="days">{DAYS.map((d) => <label key={d}><input type="checkbox" checked={a.days.includes(d)} onChange={() => change(a.id, { days: flip(a.days, d) })} />{d[0] + d.slice(1, 3).toLowerCase()}</label>)}</span>
          <label><input type="checkbox" checked={a.skip.includes(morning)} onChange={() => change(a.id, { skip: flip(a.skip, morning) })} />Skip {morning}</label>
          <label><input type="checkbox" checked={a.on} onChange={() => change(a.id, { on: !a.on })} />On</label>
        </fieldset>
      ))}
      <button disabled={busy || !touched || noDays}>Save as customer</button>
      {noDays && <p>Choose at least one day.</p>}
    </form>
  );
}
