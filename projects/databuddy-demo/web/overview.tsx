import { useCallback, useEffect, useState } from "react";
import { api, f1, nf } from "./api.ts";
import { Chart } from "./chart.tsx";

const METRIC_CHIPS: { m: string; label: string; device?: string }[] = [
  { m: "errors", label: "JS errors, all traffic" },
  { m: "signups", label: "Signups, all traffic" },
  { m: "signups", label: "Signups, iOS Safari only", device: "safari-ios" },
  { m: "sessions", label: "Sessions, all traffic" },
];

export function Overview({ meta, refresh, done, mark }: { meta: any; refresh: () => void; done: Record<string, boolean>; mark: (k: string) => void }) {
  const [inv, setInv] = useState<any>(null);
  const [chip, setChip] = useState(0);
  const [ser, setSer] = useState<any>(null);
  const [busy, setBusy] = useState("");
  const [slack, setSlack] = useState<any>(null);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    const [a, b] = await Promise.all([api("/api/investigate"), api(`/api/series?metric=${METRIC_CHIPS[chip].m}&hours=72${METRIC_CHIPS[chip].device ? "&device=" + METRIC_CHIPS[chip].device : ""}`)]);
    setInv(a.data); setSer(b.data);
  }, [chip, meta?.now]);
  useEffect(() => { load().catch((e) => setErr(String(e))); }, [load]);

  const act = async (id: string, fn: () => Promise<any>) => {
    setBusy(id); setErr("");
    try { await fn(); refresh(); await load(); } catch (e) { setErr(String(e)); } finally { setBusy(""); }
  };
  if (!inv) return <p className="boot">Reading the warehouse...</p>;
  const i = inv.incident;
  const sp = inv.spike;
  const flag = meta.flag;
  const fixed = flag.excludeDevices.length > 0;

  return (
    <div className="stack">
      {i ? (
        <section className="card" data-t="incident">
          <div className="card-h">
            <span className={`pill ${i.status === "open" ? "bad" : "good"}`}>{i.status === "open" ? "Open incident" : "Resolved"}</span>
            <h2>{i.headline}</h2>
            <span className="muted">since {i.startLabel} UTC{i.status === "open" ? ", still going" : `, back to normal by ${i.endLabel}`}</span>
          </div>
          <div className="tiles">
            <div className="tile"><span className="k">Signups on {i.top.device} / {i.top.release}</span><b className="bad-t">{f1(i.topRate)}%</b><span className="muted">of sessions, expected {f1(i.topExp)}% ({nf(i.top.signups)} vs {nf(i.top.expSignups)} signups)</span></div>
            <div className="tile"><span className="k">Missing signups so far</span><b>{nf(i.deficit)}</b><span className="muted">{Math.round(i.topShare * 100)}% from that one slice</span></div>
            <div className="tile"><span className="k">All-traffic signup rate</span><b>{f1(i.aggregate.rate)}%</b><span className="muted">expected {f1(i.aggregate.expected)}%. {i.aggregate.alerts ? "Alerts on its own." : "Too small to alert on its own: only the slice view sees it."}</span></div>
            <div className="tile"><span className="k">Excess JS errors</span><b>{nf(i.errExcess)}</b><span className="muted">{Math.round(i.errShare * 100)}% from the same slice</span></div>
          </div>

          <div className="chips" role="tablist" aria-label="Chart metric">
            {METRIC_CHIPS.map((c, k) => (
              <button key={k} role="tab" aria-selected={chip === k} className={chip === k ? "chip on" : "chip"} data-chip={k} onClick={() => { setChip(k); if (k === 2) mark("slice"); }}>{c.label}</button>
            ))}
          </div>
          {ser && <Chart points={ser.points} deploys={ser.deploys} unit={ser.unit} name={`${ser.label}${ser.device ? " (" + ser.device + ")" : ""}`} />}
          <p className="muted small">Shaded band: the metric's own normal for that hour, from the same hour on each of the previous 7 days (median, with a noise allowance). Red dots are more than 4 standard deviations outside it. Dashed line: a deploy.</p>

          <div className="grid2">
            <div>
              <h3>Who is affected</h3>
              <table className="t" data-t="slices">
                <thead><tr><th>Device / release</th><th className="r">Sessions</th><th className="r">Signups</th><th className="r">Expected</th><th className="r">z</th></tr></thead>
                <tbody>
                  {i.slices.map((s: any) => (
                    <tr key={s.key} className={s.z <= -3 ? "hot" : ""}><td>{s.key}</td><td className="r">{nf(s.sessions)}</td><td className="r">{nf(s.signups)}</td><td className="r">{nf(s.expected)}</td><td className="r">{s.z.toFixed(1)}</td></tr>
                  ))}
                </tbody>
              </table>
              <p className="muted small">z compares signups with what that slice's own history predicts for its sessions. Only z of -3 or lower counts as a cause. Countries checked: {i.countries.map((c: any) => `${c.key} ${c.deficit >= 0 ? "-" : "+"}${Math.abs(c.deficit)}`).join(", ")} signups against expected, all inside noise.</p>
            </div>
            <div>
              <h3>Why</h3>
              <ul className="plain">
                {i.errors.slice(0, 2).map((e: any) => <li key={e.msg + e.path}><code>{e.msg}</code> on <code>{e.path}</code>, {nf(e.n)} times in the window.</li>)}
                {i.deploy && <li>Release <b>{i.deploy.release}</b> shipped at {i.deploy.label} UTC, {i.deploy.minutesBeforeOnset} min before onset: {i.deploy.note}.</li>}
                <li>{Math.round(i.errShare * 100)}% of the excess errors come from {i.top.device} on {i.top.release}; every other slice is within its normal range.</li>
              </ul>
              <h3>What to do</h3>
              {i.actions.map((a: any) => (
                <div key={a.id} className="action">
                  <b>{a.title}</b>
                  <p className="muted small">{a.detail}</p>
                  {a.id === "flag-exclude" && (
                    <button className="btn primary" id="apply-flag" disabled={!a.applicable || !!busy} onClick={() => act("flag", async () => { await api("/api/flags/apply", { action: "exclude", device: i.top.device }); mark("fix"); })}>
                      {a.applicable ? `Apply: ${flag.key} off for ${i.top.device}` : fixed ? "Applied: flag excludes " + flag.excludeDevices.join(", ") : "Not applicable"}
                    </button>
                  )}
                </div>
              ))}
              {fixed && i.status === "open" && (
                <div className="callout">
                  Flag change applied at {meta.nowLabel}. The metric only recovers as new events arrive: move the demo clock forward.
                  <div className="row">
                    <button className="btn" id="adv3" disabled={!!busy} onClick={() => act("adv", async () => { await api("/api/sim/advance", { hours: 3 }); mark("recover"); })}>Advance demo clock +3 h</button>
                  </div>
                </div>
              )}
              {i.status === "resolved" && <div className="callout good">Recovered. Errors and signups on {i.top.device} are back inside their normal range after the flag change. {i.deficit ? `About ${nf(i.deficit)} signups were lost in total.` : ""}</div>}
              {!fixed && i.status === "open" && <p className="muted small">The demo clock is frozen at {meta.nowLabel} UTC until you move it.</p>}
            </div>
          </div>
        </section>
      ) : (
        <section className="card"><h2>No open incident</h2><p className="muted">Every monitored metric is inside its own normal range as of {inv.nowLabel} UTC.</p></section>
      )}

      {i && (
        <section className="card" data-t="slack">
          <div className="card-h"><h2>The alert a team would get in Slack</h2><span className="muted">composed by code from the numbers above, no model involved</span></div>
          <pre className="slack">{i.slack.replace(/[*`]/g, "")}</pre>
          <div className="row">
            <button className="btn" id="post-slack" disabled={!!busy} onClick={() => act("slack", async () => { const r = await api("/api/slack/post", {}); setSlack(r.data); mark("slack"); })}>Post to #alerts-lumen (simulated)</button>
            {slack && <span className="muted small">Posted at demo time {new Date(slack.ts * 1000).toISOString().slice(11, 16)} UTC. Nothing leaves this server.</span>}
          </div>
        </section>
      )}

      {sp && (
        <section className="card" data-t="spike">
          <div className="card-h"><span className={`pill ${sp.benign ? "good" : "warn"}`}>{sp.benign ? "Explained, no action" : "Needs a person"}</span><h2>Traffic spike {sp.startLabel} to {sp.endLabel} UTC</h2></div>
          <p>Sessions ran at <b>{nf(sp.sessions)}</b> against an expected <b>{nf(sp.expected)}</b>. {sp.verdict}</p>
          <p className="muted small">A good detector says what is not a problem as clearly as what is. This spike also trips the pageview and signup alerts below; they are the same event.</p>
        </section>
      )}

      <section className="card">
        <div className="card-h"><h2>Everything the detector flagged in the last 36 hours</h2></div>
        <table className="t" data-t="episodes">
          <thead><tr><th>Metric</th><th>Direction</th><th>From (UTC)</th><th>To (UTC)</th><th className="r">Actual</th><th className="r">Expected</th><th className="r">Peak z</th></tr></thead>
          <tbody>
            {inv.episodes.map((e: any) => (
              <tr key={e.metric + e.start}><td>{e.label}</td><td>{e.dir}</td><td>{e.startLabel}</td><td>{e.endLabel}</td><td className="r">{nf(e.actual)}</td><td className="r">{nf(e.expected)}</td><td className="r">{e.peakZ.toFixed(1)}</td></tr>
            ))}
            {!inv.episodes.length && <tr><td colSpan={7} className="muted">Nothing flagged.</td></tr>}
          </tbody>
        </table>
      </section>
      {err && <p className="err">{err}</p>}
    </div>
  );
}
