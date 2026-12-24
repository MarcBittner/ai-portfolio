import { useEffect, useState } from "react";
import read from "./api";
import { NumberField, TextField } from "./Fields";
import type { Scenario, Service } from "./types";
import { newId, num } from "./view";

const FIXES: Record<string, string> = {
  members: "Put drained servers back", cert: "Copy certificate and key", waf: "Turn on WAF blocking", irule: "Copy an iRule",
  lease: "Extend the lease pool", snat: "Add source addresses", vip_limit: "Raise a connection limit",
  max_users: "Raise the user limit", virtual_disabled: "Enable a virtual server",
};

export default function Inputs({ s, change }: { s: Scenario; change: (c: Partial<Scenario>) => void }) {
  const [virtuals, setVirtuals] = useState<string[]>([]);
  const [pick, setPick] = useState("");
  useEffect(() => {
    const stop = new AbortController();
    const t = setTimeout(() => read<{ virtuals: string[] }>("/api/virtuals", { conf: s.east_conf }, stop.signal)
      .then((r) => setVirtuals(r.virtuals)).catch(() => !stop.signal.aborted && setVirtuals([])), 300);
    return () => { clearTimeout(t); stop.abort(); };
  }, [s.east_conf]);

  const update = (id: string, c: Partial<Service>) => change({ services: s.services.map((k) => (k.id === id ? { ...k, ...c } : k)) });
  const remove = (id: string) => change({
    services: s.services.filter((k) => k.id !== id).map((k) => ({ ...k, needs: k.needs.filter((n) => n !== id) })),
  });
  const used = s.services.map((k) => k.virtual.replace("/Common/", ""));
  const free = virtuals.filter((v) => !used.includes(v));
  const chosen = free.includes(pick) ? pick : free[0];

  return (
    <>
      <section>
        <h2>Services</h2>
        <p className="lead">What the configurations cannot say: how many users, how many of them fail, how fast they can sign in again.</p>
        <div className="row">
          <TextField label="Incident" value={s.title} onChange={(title) => change({ title })} />
          <TextField label="Failing site" value={s.east_name} onChange={(east_name) => change({ east_name })} />
          <TextField label="Standby site" value={s.west_name} onChange={(west_name) => change({ west_name })} />
          <label className="field"><span>Time now (UTC)</span><input type="datetime-local" value={s.now.slice(0, 16)} onChange={(e) => e.target.value && change({ now: `${e.target.value}:00` })} /></label>
          <NumberField label="DNS moves users in" unit="min" value={s.dns} min={0} max={240} onChange={(n) => change({ dns: n! })} />
        </div>
        {s.services.map((k) => (
          <fieldset key={k.id}>
            <legend>{k.label} <small>{k.virtual}</small></legend>
            <div className="row">
              <TextField label="Name" value={k.label} onChange={(label) => update(k.id, { label })} />
              <NumberField label={`Users at ${s.east_name}`} value={k.east_users} min={0} max={5000000} onChange={(n) => update(k.id, { east_users: n! })} />
              <NumberField label="Failing" unit="%" value={k.failing_pct} min={0} max={100} decimals onChange={(n) => update(k.id, { failing_pct: n! })} />
              <NumberField label={`Users at ${s.west_name}`} value={k.west_users} min={0} max={5000000} onChange={(n) => update(k.id, { west_users: n! })} />
              <NumberField label="Sign-ins a minute" value={k.signins_per_min} min={1} max={1000000} onChange={(n) => update(k.id, { signins_per_min: n! })} />
              <NumberField label="Sessions per server" optional value={k.sessions_per_server} min={1} max={5000000} onChange={(n) => update(k.id, { sessions_per_server: n })} />
              <NumberField label="Licensed users" optional value={k.licence} min={0} max={5000000} onChange={(n) => update(k.id, { licence: n })} />
              <NumberField label="Connections per user" value={k.conns_per_user} min={0.01} max={10000} decimals onChange={(n) => update(k.id, { conns_per_user: n! })} />
              <NumberField label="SLA restore time" unit="min" value={k.sla_minutes} min={0} max={2880} onChange={(n) => update(k.id, { sla_minutes: n! })} />
              <label className="field"><span>Needs</span>
                <select value={k.needs[0] ?? ""} onChange={(e) => update(k.id, { needs: e.target.value ? [e.target.value] : [] })}>
                  <option value="">nothing else</option>
                  {s.services.filter((o) => o.id !== k.id).map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}
                </select></label>
              {s.services.length > 1 && <button onClick={() => remove(k.id)}>Remove</button>}
            </div>
          </fieldset>
        ))}
        {s.services.length < 6 && chosen && (
          <div className="row">
            <label className="field"><span>Virtual server not listed yet</span>
              <select value={chosen} onChange={(e) => setPick(e.target.value)}>{free.map((v) => <option key={v}>{v}</option>)}</select></label>
            <button onClick={() => change({ services: [...s.services, {
              id: newId(chosen, s.services.map((k) => k.id)), label: chosen, virtual: chosen, east_users: 1000, west_users: 0, failing_pct: 50,
              signins_per_min: 200, sessions_per_server: null, licence: null, conns_per_user: 1, sla_minutes: 120, needs: [], waf_exception: null, pinned: false,
            }] })}>Add service</button>
          </div>
        )}
      </section>

      <section>
        <h2>Configurations</h2>
        <p className="lead">Paste or open <code>bigip.conf</code> from each site. Add the output of <code>tmsh list sys file ssl-cert</code> for expiry dates and <code>tmsh list asm policy</code> for the blocking mode. The server works on the text in memory and keeps nothing. Leave out keys and passwords.</p>
        <div className="pair">
          <ConfBox name={s.east_name} text={s.east_conf} set={(east_conf) => change({ east_conf })} />
          <ConfBox name={s.west_name} text={s.west_conf} set={(west_conf) => change({ west_conf })} />
        </div>
      </section>

      <section>
        <h2>Minutes per fix</h2>
        <div className="row">
          {Object.entries(FIXES).map(([k, label]) => (
            <NumberField key={k} label={label} unit="min" value={s.fix_minutes[k] ?? null} min={0} max={480}
              onChange={(n) => change({ fix_minutes: { ...s.fix_minutes, [k]: n! } })} />
          ))}
        </div>
      </section>
    </>
  );
}

function ConfBox({ name, text, set }: { name: string; text: string; set: (t: string) => void }) {
  const [error, setError] = useState("");
  return (
    <div>
      <label className="field"><span>{name} configuration, {num(text.split("\n").length)} lines</span>
        <textarea spellCheck={false} value={text} onChange={(e) => set(e.target.value)} /></label>
      <label className="field"><span>Open a file for {name}</span>
        <input type="file" onChange={async (e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (!file) return;
          if (file.size > 1_400_000) return setError("That file is over 1.4 MB. Export only the ltm, apm and asm parts.");
          setError("");
          set(await file.text());
        }} /></label>
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  );
}
