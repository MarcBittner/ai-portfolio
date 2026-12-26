import { useState } from "react";
import { portsText, readPorts, readReadings, readingsText } from "./table";
import type { Fleet, Ship } from "./types";
import { MONTHS } from "./types";

type Send = (f: Fleet, title: string) => Promise<string>;

export function OwnData({ fleet, send, busy }: { fleet: Fleet; send: Send; busy: boolean }) {
  return (
    <section id="own" aria-labelledby="own-h">
      <h2 id="own-h">Use your own fleet</h2>
      <p className="hint">Your numbers stay in this browser. The server computes with them and keeps nothing.</p>
      <Voyages fleet={fleet} send={send} busy={busy} />
      <Paste title="Readings" hint="One line for each stay: ship, port, month, days at rest, percent of slime, sensor or diver." first={readingsText(fleet.readings)} button="Use these readings"
        apply={(t) => send({ ...fleet, readings: readReadings(t) }, "Your readings are in")} busy={busy} />
      <Paste title="Ports" hint="Port, mean water temperature in °C, how far summer lies above it, warmest month (1 to 12), food in the water (-1 poor, 0 usual, 1 rich), strongest dose allowed there." first={portsText(fleet.ports)} button="Use these ports"
        apply={(t) => send({ ...fleet, ports: readPorts(t) }, "Your ports are in")} busy={busy} />
    </section>
  );
}

function Paste({ title, hint, first, button, apply, busy }: { title: string; hint: string; first: string; button: string; apply: (t: string) => Promise<string>; busy: boolean }) {
  const [text, setText] = useState(first);
  const [error, setError] = useState("");
  async function go() {
    try { setError(await apply(text)); } catch (e) { setError((e as Error).message); }
  }
  return (
    <details>
      <summary>{title}</summary>
      <p className="hint">{hint}</p>
      <label>{title}<textarea rows={9} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} /></label>
      <button disabled={busy} onClick={go}>{button}</button>
      {error && <p className="error" role="alert">{error}</p>}
    </details>
  );
}

function Voyages({ fleet, send, busy }: { fleet: Fleet; send: Send; busy: boolean }) {
  const [ships, setShips] = useState(fleet.ships);
  const [costs, setCosts] = useState(fleet.costs);
  const [error, setError] = useState("");
  const change = (i: number, part: Partial<Ship>) => setShips(ships.map((s, j) => (j === i ? { ...s, ...part } : s)));
  const names = fleet.ports.map((p) => p.name);
  const fresh = (): Ship => ({ name: `Ship ${ships.length + 1}`, fuel: 50, budget: 30, slime: 5, month: ships[0]?.month ?? 3, stays: [{ port: names[0], days: 5, sea: 10 }] });
  return (
    <details>
      <summary>Voyages, prices and lab results</summary>
      <div className="line">
        <Num label="Fuel price, $ a ton" value={costs.fuel_price} set={(fuel_price) => setCosts({ ...costs, fuel_price })} />
        <Num label="Cost when barnacles take hold, $" value={costs.barnacles} set={(barnacles) => setCosts({ ...costs, barnacles })} />
        <Num label="Growth a low dose stops, %" value={costs.low} set={(low) => setCosts({ ...costs, low })} />
        <Num label="Growth a medium dose stops, %" value={costs.medium} set={(medium) => setCosts({ ...costs, medium })} />
        <Num label="Growth a high dose stops, %" value={costs.high} set={(high) => setCosts({ ...costs, high })} />
      </div>
      {ships.map((s, i) => (
        <fieldset key={i}>
          <legend>{s.name || "Ship"}</legend>
          <div className="line">
            <label>Name<input value={s.name} maxLength={40} onChange={(e) => change(i, { name: e.target.value })} /></label>
            <Num label="Fuel, tons a day" value={s.fuel} set={(fuel) => change(i, { fuel })} />
            <Num label="Treatment units" value={s.budget} set={(budget) => change(i, { budget })} />
            <Num label="Slime now, %" value={s.slime} set={(slime) => change(i, { slime })} />
            <label>Starts in<select value={s.month} onChange={(e) => change(i, { month: +e.target.value })}>{MONTHS.map((m, k) => <option key={m} value={k + 1}>{m}</option>)}</select></label>
          </div>
          {s.stays.map((x, k) => {
            const stay = (part: object) => change(i, { stays: s.stays.map((y, l) => (l === k ? { ...y, ...part } : y)) });
            return (
              <div className="line stay" key={k}>
                <label>Port {k + 1}<select value={x.port} onChange={(e) => stay({ port: e.target.value })}>{[...new Set([...names, x.port])].map((n) => <option key={n}>{n}</option>)}</select></label>
                <Num label="Days at rest" value={x.days} set={(days) => stay({ days })} />
                <Num label="Then days at sea" value={x.sea} set={(sea) => stay({ sea })} />
                {s.stays.length > 1 && <button className="quiet" onClick={() => change(i, { stays: s.stays.filter((_, l) => l !== k) })}>Remove port {k + 1}</button>}
              </div>
            );
          })}
          <div className="line">
            {s.stays.length < 7 && <button className="quiet" onClick={() => change(i, { stays: [...s.stays, { port: names[0], days: 5, sea: 10 }] })}>Add a port</button>}
            {ships.length > 1 && <button className="quiet" onClick={() => setShips(ships.filter((_, j) => j !== i))}>Remove {s.name || "this ship"}</button>}
          </div>
        </fieldset>
      ))}
      <div className="line">
        {ships.length < 8 && <button className="quiet" onClick={() => setShips([...ships, fresh()])}>Add a ship</button>}
        <button disabled={busy} onClick={async () => setError(await send({ ...fleet, ships, costs }, "New plan for your voyages"))}>Plan these voyages</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
    </details>
  );
}

function Num({ label, value, set }: { label: string; value: number; set: (x: number) => void }) {
  const [text, setText] = useState(String(value));
  // An empty field goes to the server as null, which answers with the name of the field.
  return <label>{label}<input inputMode="decimal" value={text} onChange={(e) => { setText(e.target.value); set(e.target.value.trim() === "" ? NaN : Number(e.target.value.replace(",", "."))); }} /></label>;
}
