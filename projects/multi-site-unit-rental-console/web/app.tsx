import { useCallback, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { createRoot } from "react-dom/client";

type Json = any;
async function api(path: string, method = "GET", body?: unknown): Promise<{ status: number; data: Json }> {
  const r = await fetch(path, { method, headers: { "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  return { status: r.status, data: await r.json() };
}
const money = (c: number) => `$${(c / 100).toFixed(0)}`;
const Plan = ({ plan }: { plan: string[] }) => <pre data-testid="plan">{plan.join("\n")}</pre>;

function Home({ go }: { go: (t: string) => void }) {
  return (
    <div className="card">
      <p><b>Three things a full-stack engineer on a multi-facility rental platform does in a week, each one live below.</b> The data is 24 facilities and about 24,000 units in a SQL database; every number on screen comes from a real query.</p>
      <ol className="steps">
        <li><a href="#find" onClick={() => go("find")}>Add a feature that scales.</a> Search every available unit across all sites with keyset paging, then rent one. A second rental of the same unit is refused by the database, not the screen.</li>
        <li><a href="#incident" onClick={() => go("incident")}>Fix a slow production report.</a> The delinquency report takes seconds on one facility. Reproduce it, read the query plan, apply the index, compare.</li>
        <li><a href="#review" onClick={() => go("review")}>Review the patch, hold the sprint.</a> A reviewer checks the hotfix diff line by line; the sprint board says whether the commitment still lands when scope changes.</li>
      </ol>
    </div>
  );
}

function Find() {
  const [facility, setFacility] = useState("");
  const [minSqft, setMinSqft] = useState("50");
  const [maxRent, setMaxRent] = useState("");
  const [climate, setClimate] = useState("");
  const [res, setRes] = useState<Json>(null);
  const [facs, setFacs] = useState<Json>(null);
  const [msg, setMsg] = useState("");
  const [name, setName] = useState("Dana Whitfield");

  const run = useCallback(async (after = 0) => {
    const q = new URLSearchParams({ limit: "8", after: String(after) });
    if (facility) q.set("facility", facility);
    if (minSqft) q.set("minSqft", minSqft);
    if (maxRent) q.set("maxRent", maxRent);
    if (climate) q.set("climate", climate);
    const r = await api("/api/units?" + q);
    if (r.status === 200) setRes(r.data);
    else setMsg(`${r.data.error}: ${r.data.message}`);
  }, [facility, minSqft, maxRent, climate]);

  useEffect(() => { void run(); }, [run]);
  useEffect(() => { void api("/api/facilities").then((r) => setFacs(r.data)); }, [msg]);

  async function rent(id: number) {
    const r = await api("/api/leases", "POST", { unitId: id, tenantName: name });
    setMsg(r.status === 201 ? `Lease ${r.data.leaseId} created for unit ${id}.` : `${r.status} ${r.data.error}: unit ${id} is no longer available.`);
    void run();
  }
  async function rentTwice(id: number) {
    const [a, b] = await Promise.all([api("/api/leases", "POST", { unitId: id, tenantName: "Taylor Ng" }), api("/api/leases", "POST", { unitId: id, tenantName: "Sam Ortiz" })]);
    setMsg(`Two renters pressed rent on unit ${id} at once: ${a.status} and ${b.status}. ${[a, b].filter((x) => x.status === 201).length} lease exists.`);
    void run();
  }

  return (
    <>
      <div className="card">
        <div className="row">
          <label>Facility <select aria-label="facility" value={facility} onChange={(e) => setFacility(e.target.value)}><option value="">All 24</option>{Array.from({ length: 24 }, (_, i) => <option key={i} value={i + 1}>Site {String(i + 1).padStart(2, "0")}</option>)}</select></label>
          <label>Min sq ft <input aria-label="min sqft" size={4} value={minSqft} onChange={(e) => setMinSqft(e.target.value)} /></label>
          <label>Max rent $ <input aria-label="max rent" size={5} value={maxRent} onChange={(e) => setMaxRent(e.target.value)} /></label>
          <label>Climate <select aria-label="climate" value={climate} onChange={(e) => setClimate(e.target.value)}><option value="">any</option><option value="1">controlled</option><option value="0">standard</option></select></label>
          <label>Renter <input aria-label="renter" value={name} onChange={(e) => setName(e.target.value)} /></label>
        </div>
        {res && (
          <>
            <table><thead><tr><th>Unit</th><th>Site</th><th>Size</th><th>Climate</th><th>Rent / mo</th><th></th></tr></thead>
              <tbody>{res.units.map((u: Json) => (
                <tr key={u.id}><td>{u.label} <span className="dim">#{u.id}</span></td><td>{u.facility_id}</td><td>{u.size_sqft} sq ft</td><td>{u.climate ? "controlled" : "standard"}</td><td>{money(u.rent_cents)}</td>
                  <td><button className="a" onClick={() => void rent(u.id)}>Rent</button> <button className="a g" onClick={() => void rentTwice(u.id)}>Two renters at once</button></td></tr>))}</tbody></table>
            <div className="row"><button className="a g" disabled={res.next === null} onClick={() => void run(res.next)}>Next page (keyset: after #{res.next ?? "end"})</button>
              <span className="dim" data-testid="timing">query {res.ms} ms</span></div>
            <Plan plan={res.plan} />
          </>
        )}
        {msg && <p data-testid="msg"><b>{msg}</b></p>}
      </div>
      {facs && (
        <div className="card"><b>Occupancy by facility</b> <span className="dim">one grouped query, {facs.ms} ms</span>
          <table><thead><tr><th>Site</th><th>City</th><th>Units</th><th>Occupied</th><th>Monthly rent</th></tr></thead>
            <tbody>{facs.facilities.slice(0, 6).map((f: Json) => <tr key={f.id}><td>{f.name}</td><td>{f.city}</td><td>{f.units}</td><td>{Math.round((100 * f.occupied) / f.units)}%</td><td>{money(f.monthly_rent_cents)}</td></tr>)}</tbody></table>
          <span className="dim">First 6 of 24 shown.</span></div>
      )}
    </>
  );
}

function Incident() {
  const [indexed, setIndexed] = useState<boolean | null>(null);
  const [runs, setRuns] = useState<Json[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => { void api("/api/incident/index").then((r) => setIndexed(r.data.indexed)); }, []);
  async function run(variant: string) {
    setBusy(true);
    const r = await api(`/api/incident?facility=1&variant=${variant}`);
    setRuns((x) => [r.data, ...x]);
    setBusy(false);
  }
  async function toggle(on: boolean) {
    const r = await api("/api/incident/index", "POST", { on });
    setIndexed(r.data.indexed);
  }
  const last = runs[0];
  return (
    <>
      <div className="card">
        <p><b>Ticket:</b> “The delinquency report for Site 01 hangs for several seconds in production. Property managers are refreshing it.” It lists active leases whose last payment is over 30 days old.</p>
        <ol className="steps">
          <li>Reproduce: run the report <b>as shipped</b> (one query per lease).</li>
          <li>Diagnose: read the plan below. The per-lease query has no index on <code>payments.lease_id</code>.</li>
          <li>Fix: apply migration <code>idx_payments_lease</code>, run it again, then run the single-query version.</li>
        </ol>
        <div className="row">
          <span className={"pill " + (indexed ? "ok" : "bad")} data-testid="idx">index idx_payments_lease: {indexed === null ? "…" : indexed ? "present" : "missing"}</span>
          <button className="a" disabled={busy} onClick={() => void run("per_lease")}>Run report: one query per lease</button>
          <button className="a g" disabled={busy} onClick={() => void run("joined")}>Run report: single joined query</button>
          <button className="a g" disabled={busy || indexed === true} onClick={() => void toggle(true)}>Apply index</button>
          <button className="a g" disabled={busy || indexed === false} onClick={() => void toggle(false)}>Roll back index</button>
        </div>
      </div>
      {last && (
        <div className="card">
          <div className="kv">
            <div><span>variant</span>{last.variant === "per_lease" ? "one query per lease" : "single joined query"}</div>
            <div><span>queries issued</span><b className="big">{last.queries}</b></div>
            <div><span>time in this process</span><b className="big" data-testid="ms">{last.ms} ms</b></div>
            <div><span>if each query is a 1 ms network round trip</span><b className="big">{last.roundTripMs} ms</b></div>
            <div><span>delinquent leases</span><b className="big">{last.count}</b></div>
            <div><span>index</span>{last.indexed ? "present" : "missing"}</div>
          </div>
          <Plan plan={last.plan} />
        </div>
      )}
      {runs.length > 0 && (
        <div className="card"><b>Runs this session</b>
          <table><thead><tr><th>Variant</th><th>Index</th><th>Queries</th><th>ms</th><th>Same answer</th></tr></thead>
            <tbody>{runs.map((r, i) => <tr key={i}><td>{r.variant}</td><td>{r.indexed ? "yes" : "no"}</td><td>{r.queries}</td><td>{r.ms}</td><td>{r.count === runs[0].count ? `${r.count} leases` : `${r.count} (differs!)`}</td></tr>)}</tbody></table>
        </div>
      )}
    </>
  );
}

function Review() {
  const [samples, setSamples] = useState<Json>(null);
  const [key, setKey] = useState("hotfix");
  const [out, setOut] = useState<Json>(null);
  useEffect(() => { void api("/api/review/samples").then((r) => setSamples(r.data)); }, []);
  useEffect(() => { setOut(null); }, [key]);
  if (!samples) return null;
  const patch: string = samples[key].patch;
  async function review() {
    setOut((await api("/api/review", "POST", { patch })).data);
  }
  const lines = patch.split("\n");
  return (
    <>
      <div className="card">
        <div className="row">
          {Object.keys(samples).map((k) => <button key={k} className={"a" + (k === key ? "" : " g")} onClick={() => setKey(k)}>{samples[k].title}</button>)}
        </div>
        <pre>{lines.map((l, i) => <div key={i} className={l.startsWith("+") && !l.startsWith("+++") ? "diffadd" : ""}>{l || " "}</div>)}</pre>
        <button className="a" onClick={() => void review()}>Review this patch</button>
        {out && (
          <div data-testid="review">
            <p><span className={"pill " + (out.verdict === "approve" ? "ok" : "bad")}>{out.verdict === "approve" ? "approve" : "changes requested"}</span> <span className="dim">{out.findings.length} finding(s)</span></p>
            <table><tbody>{out.findings.map((f: Json, i: number) => (
              <tr key={i}><td><span className={"pill " + (f.severity === "block" ? "bad" : "warn")}>{f.severity}</span></td><td><code>{f.file}{f.line ? `:${f.line}` : ""}</code></td><td><b>{f.rule}</b>: {f.message}</td></tr>))}</tbody></table>
          </div>
        )}
      </div>
      <Sprint />
    </>
  );
}

function Sprint() {
  const [s, setS] = useState<Json>(null);
  const [title, setTitle] = useState("Customer-requested bulk move-out");
  const apply = (r: { data: Json }) => setS((p: Json) => ({ ...p, ...r.data }));
  useEffect(() => { void api("/api/sprint").then((r) => setS(r.data)); }, []);
  if (!s) return null;
  const f = s.forecast;
  return (
    <div className="card">
      <b>Sprint commitment</b> <span className="dim">day {s.day} of {s.length}</span>
      <div className="row"><span className={"pill " + (f.status === "on_track" ? "ok" : "bad")} data-testid="sprint-status">{f.status === "on_track" ? "on track" : "at risk"}</span><span data-testid="sprint-note">{f.note}</span></div>
      <table><thead><tr><th>Item</th><th>Pts</th><th>Status</th><th></th></tr></thead>
        <tbody>{s.items.map((i: Json) => (
          <tr key={i.id}><td>{i.title}</td><td>{i.points}</td><td>{i.status}</td>
            <td>{i.status !== "done" && <button className="a g" onClick={() => void api(`/api/sprint/items/${i.id}`, "PATCH", { status: "done" }).then(apply)}>Done</button>} {i.status === "todo" && <button className="a g" onClick={() => void api(`/api/sprint/items/${i.id}`, "DELETE").then(apply)}>Cut from sprint</button>}</td></tr>))}</tbody></table>
      <div className="row"><input aria-label="new item" size={34} value={title} onChange={(e) => setTitle(e.target.value)} />
        <button className="a" onClick={() => void api("/api/sprint/items", "POST", { title, points: 8 }).then(apply)}>Add as 8 points</button></div>
    </div>
  );
}

function App() {
  const [tab, setTab] = useState(location.hash.slice(1) || "home");
  const go = (t: string) => setTab(t);
  const panes: Record<string, [string, ReactNode]> = {
    home: ["Start here", <Home go={go} />],
    find: ["1 · Find and rent units", <Find />],
    incident: ["2 · Production incident", <Incident />],
    review: ["3 · Review and sprint", <Review />],
  };
  return (
    <>
      <div className="tabs">{Object.entries(panes).map(([k, [label]]) => <button key={k} className={tab === k ? "on" : ""} onClick={() => { setTab(k); location.hash = k; }}>{label}</button>)}</div>
      {panes[tab]?.[1] ?? panes.home[1]}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
