import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";

let client = "c1";

async function gql<T>(query: string, variables: object = {}): Promise<T> {
  const res = await fetch("/graphql", { method: "POST", headers: { "content-type": "application/json", "x-client": client }, body: JSON.stringify({ query, variables }) });
  const body = await res.json();
  if (body.errors?.length) throw new Error(body.errors[0].message);
  return body.data;
}

const money = (n: number | null) => (n === null ? "hidden" : `$${n.toLocaleString("en-US")}`);
type Line = { key: string; label: string; spend: number; installs: number; cpi: number; ctr: number; trials: number; subs: number; revenue: number | null; roas: number | null };
const LINE = "key label spend installs cpi ctr trials subs revenue roas";

function useAction() {
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const run = async (name: string, fn: () => Promise<void>) => {
    setBusy(name); setError("");
    try { await fn(); } catch (e) { setError((e as Error).message); }
    setBusy("");
  };
  return { busy, error, run, setError };
}

function LineTable({ lines }: { lines: Line[] }) {
  return (
    <div className="scroll"><table>
      <thead><tr><th>Group</th><th>Spend</th><th>Installs</th><th>Cost per install</th><th>Click rate</th><th>Trials</th><th>Paid subs</th><th>Revenue</th><th>ROAS</th></tr></thead>
      <tbody>{lines.map((l) => (
        <tr key={l.key}><td>{l.label}</td><td>{money(l.spend)}</td><td>{l.installs}</td><td>${l.cpi}</td><td>{l.ctr}%</td><td>{l.trials}</td><td>{l.subs}</td><td>{money(l.revenue)}</td><td>{l.roas ?? "hidden"}</td></tr>
      ))}</tbody>
    </table></div>
  );
}

type Proj = { history: { date: string; spend: number }[]; forecast: { date: string; spend: number; low: number; high: number }[]; monthEndTotal: number; monthToDate: number; slopePerDay: number };

function Chart({ p }: { p: Proj }) {
  const all = [...p.history.map((h) => h.spend), ...p.forecast.map((f) => f.high)];
  const max = Math.max(...all) * 1.05;
  const n = p.history.length + p.forecast.length;
  const x = (i: number) => 10 + (i / (n - 1)) * 980;
  const y = (v: number) => 180 - (v / max) * 170;
  const hist = p.history.map((h, i) => `${x(i)},${y(h.spend)}`).join(" ");
  const off = p.history.length;
  const fc = p.forecast.map((f, i) => `${x(off + i)},${y(f.spend)}`).join(" ");
  const band = [...p.forecast.map((f, i) => `${x(off + i)},${y(f.high)}`), ...p.forecast.map((f, i) => `${x(off + p.forecast.length - 1 - i)},${y(p.forecast[p.forecast.length - 1 - i].low)}`)].join(" ");
  return (
    <svg viewBox="0 0 1000 190" role="img" aria-label="daily spend and forecast">
      <polygon points={band} fill="#9bbbe8" opacity=".45" />
      <polyline points={hist} fill="none" stroke="#1f5fbf" strokeWidth="2" />
      <polyline points={fc} fill="none" stroke="#1f5fbf" strokeWidth="2" strokeDasharray="5 4" />
    </svg>
  );
}

function Reports({ apps }: { apps: { id: string; name: string }[] }) {
  const [groupBy, setGroupBy] = useState("CHANNEL");
  const [appId, setAppId] = useState("");
  const [lines, setLines] = useState<Line[]>([]);
  const [proj, setProj] = useState<Proj>();
  const [link, setLink] = useState("");
  const [hide, setHide] = useState(true);
  const { busy, error, run } = useAction();
  const view = { groupBy, appId: appId || null, days: 30 };

  useEffect(() => {
    run("load", async () => {
      setLines((await gql<{ report: Line[] }>(`query($v: ViewInput!){ report(view:$v){ ${LINE} } }`, { v: view })).report);
      setProj((await gql<{ projection: Proj }>(`query($a: ID){ projection(appId:$a){ monthEndTotal monthToDate slopePerDay history{date spend} forecast{date spend low high} } }`, { a: appId || null })).projection);
    });
  }, [groupBy, appId]);

  return (
    <>
      <section>
        <h2>Cross-channel performance, last 30 days</h2>
        <div className="row">
          <label>Group by <select value={groupBy} onChange={(e) => setGroupBy(e.target.value)} aria-label="group by">
            {["CHANNEL", "APP", "CREATIVE", "DAY"].map((g) => <option key={g} value={g}>{g.toLowerCase()}</option>)}</select></label>
          <label>App <select value={appId} onChange={(e) => setAppId(e.target.value)} aria-label="app">
            <option value="">all of this client's apps</option>{apps.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
        </div>
        {error && <p className="out bad">{error}</p>}
        <LineTable lines={lines} />
      </section>
      <section>
        <h2>Spend history and projection</h2>
        {proj && <>
          <Chart p={proj} />
          <p>Spend this month so far: <b>{money(proj.monthToDate)}</b>. Projected to month end: <b data-testid="month-end">{money(proj.monthEndTotal)}</b> (trend {proj.slopePerDay >= 0 ? "+" : ""}${proj.slopePerDay} per day, 90% band shaded).</p>
          <p className="muted">Straight-line fit on the last 28 days. Solid line is history, dashed is forecast.</p>
        </>}
      </section>
      <section>
        <h2>Share this view with the client</h2>
        <div className="row">
          <label><input type="checkbox" checked={hide} onChange={(e) => setHide(e.target.checked)} /> hide revenue and ROAS</label>
          <button disabled={busy === "share"} onClick={() => run("share", async () => {
            const t = (await gql<{ share: string }>("mutation($v: ViewInput!, $h: Boolean!){ share(view:$v, hideRevenue:$h) }", { v: view, h: hide })).share;
            setLink(`${location.origin}${location.pathname}#/s/${t}`);
          })}>Create share link</button>
        </div>
        {link && <p className="out">Read-only link: <a href={link} data-testid="share-link">{link}</a></p>}
      </section>
    </>
  );
}

function Shared({ token }: { token: string }) {
  const [data, setData] = useState<{ view: string; clientName: string; lines: Line[] } | null | undefined>();
  useEffect(() => {
    gql<{ sharedReport: any }>(`query($t: String!){ sharedReport(token:$t){ view clientName lines{ ${LINE} } } }`, { t: token }).then((d) => setData(d.sharedReport));
  }, [token]);
  return (
    <main>
      <h1>Shared report</h1>
      {data === undefined ? <p>Loading…</p> : data === null ? <p className="out bad">This link does not exist or has expired.</p> : (
        <section>
          <p><b>{data.clientName}</b> · {data.view} · read only</p>
          <LineTable lines={data.lines} />
        </section>
      )}
      <p><a href="#/">Back to the hub</a></p>
    </main>
  );
}

type Asset = { id: string; name: string; kind: string; sizeMB: number; tags: string[]; copy: string[]; origin: string };
type Concept = { id: string; name: string; angle: string; app: { name: string }; assets: Asset[] };
type Sugg = { tags: string[]; copy: { text: string; ok: boolean; why: string }[]; source: string; note: string };

function Creative() {
  const [concepts, setConcepts] = useState<Concept[]>([]);
  const [plan, setPlan] = useState<{ added: string[]; changed: string[]; missing: string[] }>();
  const [up, setUp] = useState("");
  const [sugg, setSugg] = useState<Record<string, Sugg>>({});
  const [msg, setMsg] = useState("");
  const { busy, error, run } = useAction();
  const fileRef = useRef<HTMLInputElement>(null);

  const load = async () => {
    setConcepts((await gql<{ concepts: Concept[] }>("{ concepts { id name angle app{name} assets{ id name kind sizeMB tags copy origin } } }")).concepts);
    setPlan((await gql<{ syncPlan: any }>('{ syncPlan(conceptId:"k1"){ added changed missing } }')).syncPlan);
  };
  useEffect(() => { run("load", load); }, []);

  async function sendChunks(file: Blob, name: string) {
    const s = (await gql<{ startUpload: any }>("mutation($c:ID!,$n:String!,$s:Float!){ startUpload(conceptId:$c,name:$n,size:$s){ id chunkSize } }", { c: "k1", n: name, s: file.size })).startUpload;
    let offset = 0;
    const put = async (stopAt?: number, start?: number) => {
      if (start !== undefined) offset = start;
      while (offset < file.size) {
        if (stopAt !== undefined && offset >= stopAt) return false;
        const r = await fetch(`/upload/${s.id}?offset=${offset}`, { method: "PUT", headers: { "content-type": "application/octet-stream" }, body: file.slice(offset, offset + s.chunkSize) });
        const j = await r.json();
        if (!r.ok) {
          if (r.status === 409) { offset = j.expected; continue; }
          throw new Error(j.error);
        }
        offset = j.received;
        setUp(`${name}: ${Math.round((offset / file.size) * 100)}% (${(offset / 1048576).toFixed(1)} of ${(file.size / 1048576).toFixed(1)} MB)`);
      }
      return true;
    };
    return { id: s.id, put, file };
  }

  const finish = async (id: string, size: number) => {
    const u = (await gql<{ upload: { sha256: string; done: boolean } }>("query($i:ID!){ upload(id:$i){ sha256 done } }", { i: id })).upload;
    setUp((t) => `${t} · stored, server checksum ${u.sha256.slice(0, 16)}… over ${size} bytes`);
    await load();
  };

  return (
    <>
      <section>
        <h2>Concepts and assets</h2>
        {error && <p className="out bad">{error}</p>}
        {concepts.map((c) => (
          <div key={c.id}>
            <h3>{c.name} <span className="muted">· {c.app.name} · {c.angle}</span></h3>
            <div className="scroll"><table>
              <thead><tr><th>Asset</th><th>Type</th><th>Size</th><th>From</th><th>Tags</th><th>Ad copy</th><th></th></tr></thead>
              <tbody>{c.assets.map((a) => (
                <tr key={a.id}><td>{a.name}</td><td>{a.kind}</td><td>{a.sizeMB} MB</td><td>{a.origin}</td><td>{a.tags.join(", ")}</td><td className="wrap">{a.copy.join(" / ")}</td>
                  <td><button className="ghost" disabled={busy === a.id} onClick={() => run(a.id, async () => setSugg({ ...sugg, [a.id]: (await gql<{ suggest: Sugg }>("mutation($a:ID!){ suggest(assetId:$a){ tags copy{text ok why} source note } }", { a: a.id })).suggest }))}>
                    {busy === a.id ? "drafting…" : "suggest tags and copy"}</button></td></tr>
              ))}</tbody>
            </table></div>
            {c.assets.filter((a) => sugg[a.id]).map((a) => (
              <div className="out" key={a.id}>
                <b>{a.name}</b>: {sugg[a.id].note}
                <ul>{sugg[a.id].copy.map((l) => <li key={l.text}>{l.text} {l.ok ? <span className="badge ok">passes checks</span> : <span className="badge bad">{l.why}</span>}</li>)}</ul>
                <button onClick={() => run("accept", async () => {
                  await gql("mutation($a:ID!,$t:[String!]!,$l:[String!]!){ accept(assetId:$a,tags:$t,lines:$l){ id } }", { a: a.id, t: sugg[a.id].tags, l: sugg[a.id].copy.filter((l) => l.ok).map((l) => l.text) });
                  setSugg({ ...sugg, [a.id]: undefined as any }); await load();
                })}>Accept the lines that pass</button>
              </div>
            ))}
          </div>
        ))}
      </section>
      <section>
        <h2>Large-file upload</h2>
        <p className="muted">The file goes up in 256 KB pieces. If the connection drops, the upload asks the server where it stopped and carries on from there. The server checksums the whole file.</p>
        <div className="row">
          <button disabled={!!busy} onClick={() => run("up", async () => {
            const blob = new Blob([new Uint8Array(24 * 1048576).map((_, i) => (i * 31) & 255)]);
            const t = await sendChunks(blob, "demo_upload_24mb.mp4");
            await t.put(10 * 1048576);
            const st = (await gql<{ upload: { received: number } }>("query($i:ID!){ upload(id:$i){ received } }", { i: t.id })).upload;
            setUp((x) => `${x} · connection dropped, server has ${st.received} bytes, resuming from there`);
            await t.put(undefined, st.received);
            await finish(t.id, blob.size);
          })}>Upload a 24 MB file, drop the connection halfway</button>
          <input ref={fileRef} type="file" aria-label="choose a file" />
          <button disabled={!!busy} onClick={() => run("up", async () => {
            const f = fileRef.current?.files?.[0];
            if (!f) throw new Error("choose a file first");
            const t = await sendChunks(f, f.name);
            await t.put();
            await finish(t.id, f.size);
          })}>Upload chosen file</button>
        </div>
        {up && <p className="out" data-testid="upload-status">{up}</p>}
      </section>
      <section>
        <h2>Team folder sync</h2>
        <p className="muted">Compares the connected team folder (a simulated listing) with this concept's assets by name and size.</p>
        {plan && <p>New in folder: <b>{plan.added.join(", ") || "none"}</b> · Changed size: <b>{plan.changed.join(", ") || "none"}</b> · Only in the platform: <b>{plan.missing.join(", ") || "none"}</b></p>}
        <button disabled={busy === "sync"} onClick={() => run("sync", async () => {
          const r = (await gql<{ syncFolder: { added: string[]; changed: string[] } }>('mutation{ syncFolder(conceptId:"k1"){ added changed missing } }')).syncFolder;
          setMsg(`Imported ${r.added.length} new and updated ${r.changed.length} changed file(s).`);
          await load();
        })}>Sync folder now</button>
        {msg && <p className="out" data-testid="sync-msg">{msg}</p>}
      </section>
    </>
  );
}

type Run = { id: string; startedAt: string; status: string; attempts: number; backoffMs: number[]; rowsPulled: number; expectedRows: number; durationMs: number; error: string | null };
type Conn = { id: string; name: string; kind: string; pulls: string; state: string; successRate: number; lastSuccessAt: string | null; alert: string | null; runs: Run[] };

function Integrations() {
  const [conns, setConns] = useState<Conn[]>([]);
  const [open, setOpen] = useState("t1");
  const { busy, error, run } = useAction();
  const load = async () => setConns((await gql<{ connectors: Conn[] }>("{ connectors { id name kind pulls state successRate lastSuccessAt alert runs(last: 14){ id startedAt status attempts backoffMs rowsPulled expectedRows durationMs error } } }")).connectors);
  useEffect(() => { run("load", load); }, []);
  const sel = conns.find((c) => c.id === open);
  return (
    <>
      <section>
        <h2>Connectors</h2>
        {error && <p className="out bad">{error}</p>}
        <div className="scroll"><table>
          <thead><tr><th>Connector</th><th>Pulls</th><th>State</th><th>7-run success</th><th>Last success</th><th>Alert</th><th></th></tr></thead>
          <tbody>{conns.map((c) => (
            <tr key={c.id}><td><button className="ghost" onClick={() => setOpen(c.id)}>{c.name}</button></td><td className="wrap">{c.pulls}</td>
              <td><span className={`badge ${c.state}`}>{c.state}</span></td><td>{c.successRate}%</td><td>{c.lastSuccessAt?.slice(0, 16).replace("T", " ") ?? "never"}</td><td className="wrap">{c.alert ?? ""}</td>
              <td><button disabled={busy === c.id} onClick={() => run(c.id, async () => { await gql("mutation($i:ID!){ runConnector(id:$i){ id } }", { i: c.id }); await load(); })}>Run now</button></td></tr>
          ))}</tbody>
        </table></div>
        <p className="muted">Responses come from a scripted sandbox (no real ad accounts). Rate limits retry with doubling waits, up to 4 attempts; an expired credential is not retried; a short pull is flagged partial.</p>
      </section>
      {sel && (
        <section>
          <h2>Run history: {sel.name}</h2>
          <div className="scroll"><table>
            <thead><tr><th>Started</th><th>Result</th><th>Attempts</th><th>Waits</th><th>Rows</th><th>Duration</th><th>Detail</th></tr></thead>
            <tbody>{sel.runs.map((r) => (
              <tr key={r.id}><td>{r.startedAt.slice(0, 16).replace("T", " ")}</td><td><span className={`badge ${r.status}`}>{r.status}</span></td><td>{r.attempts}</td>
                <td>{r.backoffMs.map((b) => `${b / 1000}s`).join(", ")}</td><td>{r.rowsPulled} / {r.expectedRows}</td><td>{(r.durationMs / 1000).toFixed(1)}s</td><td className="wrap">{r.error ?? ""}</td></tr>
            ))}</tbody>
          </table></div>
        </section>
      )}
    </>
  );
}

function Hub() {
  const [tab, setTab] = useState("reports");
  const [clients, setClients] = useState<{ id: string; name: string; apps: { id: string; name: string }[] }[]>([]);
  const [cid, setCid] = useState("c1");
  useEffect(() => { gql<{ clients: typeof clients }>("{ clients { id name apps{ id name } } }").then((d) => setClients(d.clients)); }, []);
  client = cid;
  const apps = clients.find((c) => c.id === cid)?.apps ?? [];
  return (
    <main>
      <div className="top">
        <div>
          <h1>Growth reporting hub</h1>
          <p className="muted">One place for a mobile growth team: spend and subscription reports, creative assets, and the data feeds behind them. Synthetic data for two made-up clients.
            {" "}<a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/growth-reporting-hub">Code and design notes</a></p>
        </div>
        <label>Client <select value={cid} onChange={(e) => setCid(e.target.value)} aria-label="client">{clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      </div>
      <section className="guide">
        <b>Try this in about three minutes</b>
        <ol>
          <li><b>Reports:</b> group by creative, then create a share link and open it. The shared view hides revenue.</li>
          <li><b>Creative:</b> upload the 24 MB test file with the dropped connection, sync the team folder, then ask for tag and copy suggestions.</li>
          <li><b>Integrations:</b> run the attribution partner and read its retry waits; the iOS store feed is failing on an expired credential.</li>
        </ol>
        <span className="muted">Switch the client at the top right: the other client's apps and assets are out of scope. The same data is exposed to AI tools at <code>POST /mcp</code>.</span>
      </section>
      <nav>{[["reports", "Reports"], ["creative", "Creative"], ["integrations", "Integrations"]].map(([k, l]) => <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>)}</nav>
      <div key={cid}>
        {tab === "reports" && <Reports apps={apps} />}
        {tab === "creative" && <Creative />}
        {tab === "integrations" && <Integrations />}
      </div>
    </main>
  );
}

function Root() {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => { const f = () => setHash(location.hash); addEventListener("hashchange", f); return () => removeEventListener("hashchange", f); }, []);
  const m = hash.match(/^#\/s\/([\w-]+)$/);
  return m ? <Shared token={m[1]} /> : <Hub />;
}

createRoot(document.getElementById("root")!).render(<Root />);
