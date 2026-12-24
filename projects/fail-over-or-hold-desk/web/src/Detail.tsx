import { useState } from "react";
import { NumberField, TextField } from "./Fields";
import type { Advice, Excerpt, Scenario, Service } from "./types";
import { num } from "./view";

export default function Detail({ s, x, busy, change, applyFix }: {
  s: Scenario; x: Advice; busy: boolean; change: (c: Partial<Scenario>) => void; applyFix: (id: string) => void;
}) {
  const svc = s.services.find((k) => k.id === x.id)!;
  const update = (c: Partial<Service>) => change({ services: s.services.map((k) => (k.id === x.id ? { ...k, ...c } : k)) });
  const planned = new Set(x.schedule.map((f) => f.id));
  const wafOpen = x.findings.some((f) => f.kind === "waf" || f.kind === "waf_accepted");
  const need = svc.east_users + svc.west_users;
  const top = Math.max(need, 1) * 1.6;

  return (
    <section className="detail">
      <h3>{x.label}: can {s.west_name} carry it?</h3>
      <p className="lead">{x.reason}</p>
      <label className="check"><input type="checkbox" checked={svc.pinned} onChange={(e) => update({ pinned: e.target.checked })} /> Keep this service at {s.east_name} whatever the plan says</label>

      {x.limits.length > 0 && <>
        <h4>Limits at {s.west_name} as it stands</h4>
        <p>Needed after a full move: {num(need)} users{svc.west_users > 0 && ` (${num(svc.east_users)} from ${s.east_name}, ${num(svc.west_users)} already there)`}. The black line marks it.</p>
        <ul className="limits">
          {x.limits.map((l) => (
            <li key={l.kind}>
              <span>{l.label}</span>
              <span className="track" title={`${l.label}: ${num(l.users)} users, needed ${num(need)}`}>
                <i className={l.users < need ? "short" : ""} style={{ width: `${Math.min(100, (100 * l.users) / top)}%` }} />
                <u style={{ left: `${(100 * need) / top}%` }} />
              </span>
              <span><b>{num(l.users)}</b>{l.users < need ? `, ${num(need - l.users)} short` : ", enough"}<small>{l.detail}</small></span>
            </li>
          ))}
        </ul>
      </>}

      {x.findings.length === 0 && <p>Nothing in the {s.west_name} configuration stands in the way of this service.</p>}
      {x.findings.map((f, i) => (
        <article key={i} className={`finding ${f.stops ? "stops" : ""}`}>
          <h4><span className={`tag ${f.stops ? "bad" : "quiet-tag"}`}>{f.stops ? "Stops the move" : "Note"}</span> {f.title}</h4>
          <p>{f.detail}</p>
          {(f.east || f.west) && <div className={f.east && f.west ? "pair" : ""}>{f.east && <Side name={s.east_name} x={f.east} />}{f.west && <Side name={s.west_name} x={f.west} />}</div>}
        </article>
      ))}

      {x.fixes.length > 0 && <>
        <h4>Fixes at {s.west_name}</h4>
        <p><small>Marking a fix done changes the {s.west_name} configuration held here and plans again. It sends nothing to a device, and the clock stays where it is.</small></p>
        {x.fixes.map((f) => (
          <article key={f.id} className="fixrow">
            <div>
              <b>{f.title}</b>
              <small>{f.minutes} min. Agree with: {f.owner}. {planned.has(f.id) ? "In the plan." : x.moved ? "Not in the plan: it does not pay for its time." : `Not in the plan: this service stays at ${s.east_name}.`}</small>
              <pre>{f.command}</pre>
            </div>
            <button disabled={busy} onClick={() => applyFix(f.id)}>Mark done at {s.west_name}</button>
          </article>
        ))}
      </>}

      {wafOpen && <Exception s={s} svc={svc} update={update} />}
    </section>
  );
}

function Side({ name, x }: { name: string; x: Excerpt }) {
  return <figure><figcaption>{name}, line {x.line}: {x.object}</figcaption><pre>{x.text}</pre></figure>;
}

function Exception({ s, svc, update }: { s: Scenario; svc: Service; update: (c: Partial<Service>) => void }) {
  const [by, setBy] = useState(svc.waf_exception?.by ?? "Security Architecture on call");
  const [minutes, setMinutes] = useState<number | null>(svc.waf_exception?.minutes ?? s.repair);
  return (
    <fieldset>
      <legend>Run without WAF blocking for a while</legend>
      <p>An exception counts only if it lasts at least as long as the repair, {s.repair} minutes. It is written into the work note.</p>
      <div className="row">
        <TextField label="Accepted by" value={by} onChange={setBy} />
        <NumberField label="Valid for" unit="min" min={1} max={2880} value={minutes} onChange={setMinutes} />
        <button disabled={!by.trim() || !minutes} onClick={() => update({ waf_exception: { by: by.trim(), minutes: minutes! } })}>Accept the risk</button>
        {svc.waf_exception && <button onClick={() => update({ waf_exception: null })}>Withdraw the exception</button>}
      </div>
    </fieldset>
  );
}
