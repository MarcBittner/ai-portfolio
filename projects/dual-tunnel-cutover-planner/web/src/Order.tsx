import { Fragment, useState } from "react";
import type { Analysis, Package, Settings, SiteOptions } from "./types";
import { PROVE, stepName, within } from "./view";

const NONE: SiteOptions = { may_go_dark: false, console: false, nat: false };

export function Rules({ a, pkg, set }: { a: Analysis; pkg: Package; set: (s: Settings) => void }) {
  const s = pkg.settings;
  const site = (name: string, patch: Partial<SiteOptions>) =>
    set({ ...s, sites: { ...s.sites, [name]: { ...NONE, ...s.sites[name], ...patch } } });
  const number = (key: "window_hours" | "step_minutes", text: string, max: number) => (
    <label>{text}
      <input key={s[key]} type="number" min={1} max={max} defaultValue={s[key]}
        onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }}
        onBlur={(e) => {
          const v = within(e.target.value, 1, max, s[key]);
          e.target.value = String(v);
          if (v !== s[key]) set({ ...s, [key]: key === "step_minutes" ? Math.round(v) : v });
        }} />
    </label>
  );
  return (
    <section aria-labelledby="h-rules">
      <h2 id="h-rules">Rules for this window</h2>
      <div className="row fields">
        <label>Paths each site keeps
          <select value={s.min_paths} onChange={(e) => set({ ...s, min_paths: Number(e.target.value) })}>
            <option value={1}>at least 1</option><option value={2}>2, where it has 2</option>
          </select>
        </label>
        <label>Window opens (Z)<input key={s.window_start} defaultValue={s.window_start} size={6} placeholder="22:00" onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }} onBlur={(e) => {
          const v = e.target.value.trim();
          if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(v)) e.target.value = s.window_start;
          else if (v !== s.window_start) set({ ...s, window_start: v });
        }} /></label>
        {number("window_hours", "Hours", 24)}
        {number("step_minutes", "Minutes per step", 240)}
      </div>
      <p className="note">A hub is taken to have staff on site. Any other gateway is reached only through its tunnels, unless you tick Console on site.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Site</th><th>Paths today</th><th>May go dark</th><th>Console on site</th><th>Circuit behind NAT</th></tr></thead>
          <tbody>
            {a.sites.map((x) => {
              const o = { ...NONE, ...s.sites[x.site] };
              const box = (key: keyof SiteOptions, text: string) => (
                <td><input type="checkbox" aria-label={`${x.site} ${text}`} checked={o[key]} onChange={(e) => site(x.site, { [key]: e.target.checked })} /></td>
              );
              return (
                <tr key={x.site}><th scope="row">{x.site}</th><td>{x.full}</td>
                  {box("may_go_dark", "may go dark")}{box("console", "console on site")}{box("nat", "circuit behind NAT")}</tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function Order({ a, pkg, busy, onFail, onEnd, stuck }: {
  a: Analysis; pkg: Package; busy: boolean; onFail: (id: string) => void; onEnd: () => void; stuck: boolean;
}) {
  const [open, setOpen] = useState<string | null>(null);
  const { plan } = a;
  const failed = pkg.run?.failed ?? [];
  const name = (id: string) => { const c = pkg.changes.find((x) => x.id === id); return c ? `${id} ${stepName(c)}` : id; };
  const heading = plan.status === "complete" ? "Safe order"
    : plan.status === "none" ? "No safe order: this is as far as anyone can go" : "What is still safe to do";
  return (
    <section aria-labelledby="h-order">
      <h2 id="h-order">{heading}</h2>
      {stuck && (
        <p className="note"><b>Bridge the hubs</b> splits each hub change in two: first the hub accepts both suites, and once every site has moved it retires the old one.</p>
      )}
      {failed.length > 0 && (
        <div className="rehearsal row between">
          <span><b>Rehearsal.</b> {failed.map(name).join(", ")} failed and rolled back. {pkg.run!.done.length} steps are in. The rest was planned again from here.</span>
          <button disabled={busy} onClick={onEnd}>End rehearsal</button>
        </div>
      )}
      <div className="scroll">
        <table className="steps stack">
          <thead><tr><th>#</th><th>Time</th><th>Step</th><th>Sites after it</th><th>Action</th></tr></thead>
          <tbody>
            {plan.steps.map((s, i) => (
              <Fragment key={s.id}>
                {i === plan.fits && <Stop a={a} />}
                <tr className={i >= plan.fits ? "next" : ""}>
                  <td data-label="Step">{(pkg.run?.done.length ?? 0) + i + 1}</td><td data-label="Time">{s.clock}</td>
                  <td><b>{s.id}</b> {stepName(s)} <span className={`layer ${s.layer}`}>{s.layer}</span></td>
                  <td>{s.dark.length ? <b className="bad">{s.dark.join(", ")} dark</b> : s.reduced.length ? `One path fewer: ${s.reduced.join(", ")}` : "All paths up"}</td>
                  <td className="acts">
                    <button className="small" aria-expanded={open === s.id} onClick={() => setOpen(open === s.id ? null : s.id)}>Commands</button>
                    <button className="small" disabled={busy} onClick={() => onFail(s.id)}>This step failed</button>
                  </td>
                </tr>
                {open === s.id && (
                  <tr><td colSpan={5} className="detail">
                    <b>1. Paste</b><pre>{s.paste.join("\n")}</pre>
                    <b>2. Prove it</b><p className="note">{PROVE}</p><pre>{s.prove.join("\n")}</pre>
                    {s.expect.length > 0 && <><b>Expect</b><ul>{s.expect.map((e) => <li key={e}>{e}</li>)}</ul></>}
                    <b>3. Keep it, only if the output matches</b><pre>{s.keep.join("\n")}</pre>
                    <p><b>If it fails.</b> {s.back}</p>
                  </td></tr>
                )}
              </Fragment>
            ))}
            {plan.steps.length === 0 && <tr><td colSpan={5}>No step is safe from here.</td></tr>}
          </tbody>
        </table>
      </div>
      {plan.held.length > 0 && (
        <>
          <h3>{failed.length ? "Withheld, and why" : "Blocked, and why"}</h3>
          <ul className="held">{plan.held.map((h) => <li key={h.id}><b>{name(h.id)}.</b> {h.why}</li>)}</ul>
        </>
      )}
    </section>
  );
}

function Stop({ a }: { a: Analysis }) {
  return (
    <tr className="stop"><td colSpan={5}>
      <b>Window closes {a.window_end}. It is safe to stop here.</b>{" "}
      {a.plan.gap.length > 0 && <>Still open until the next window: {a.plan.gap.join("; ")}.</>}
    </td></tr>
  );
}
