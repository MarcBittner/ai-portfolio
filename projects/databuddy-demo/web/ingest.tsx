import { useState } from "react";
import { api, nf } from "./api.ts";

const KEY = "pk_demo_lumen";
const UA_IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 Version/18.1 Mobile/15E148 Safari/604.1";
const UA_MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) AppleWebKit/605.1.15 Version/17.6 Safari/605.1.15";
const UA_BOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)";

type Preset = { id: string; label: string; what: string; key?: string; ua: string; dnt?: boolean; ev: Record<string, unknown>; fresh?: boolean };
const PRESETS: Preset[] = [
  { id: "ok", label: "A normal pageview", what: "Accepted, queued, stored with a daily-rotating visitor id.", ua: UA_IPHONE, ev: { type: "pageview", path: "/pricing", ref: "google", country: "DE", release: "2.41.0" }, fresh: true },
  { id: "dupe", label: "Send the same event again", what: "A retry after a lost response. Same id, so it is counted once.", ua: UA_IPHONE, ev: { type: "pageview", path: "/pricing", ref: "google", country: "DE", release: "2.41.0" } },
  { id: "bot", label: "From a crawler", what: "Automated user agents are dropped before anything is stored.", ua: UA_BOT, ev: { type: "pageview", path: "/", country: "US" }, fresh: true },
  { id: "dnt", label: "With Do Not Track on", what: "The visitor's signal is honored: the event is dropped, not stored.", ua: UA_MAC, dnt: true, ev: { type: "pageview", path: "/docs", country: "GB" }, fresh: true },
  { id: "old", label: "Timestamp from last week", what: "Rejected with a reason: late events beyond 24 hours would rewrite closed rollups.", ua: UA_MAC, ev: { type: "pageview", path: "/", ts: 1796000000 }, fresh: true },
  { id: "path", label: "Malformed path", what: "Rejected per event, the rest of a batch would still go through.", ua: UA_MAC, ev: { type: "pageview", path: "pricing" }, fresh: true },
  { id: "key", label: "Unknown site key", what: "401 before any parsing of the events.", key: "pk_nope", ua: UA_MAC, ev: { type: "pageview", path: "/" }, fresh: true },
];

export function Ingest({ mark, refresh }: { mark: (k: string) => void; refresh: () => void }) {
  const [last, setLast] = useState<{ req: any; status: number; res: any; row: any; hdr: string } | null>(null);
  const [lastId, setLastId] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);

  const send = async (p: Preset) => {
    setBusy(true);
    try {
      const id = p.fresh ? "pg-" + Math.random().toString(36).slice(2, 10) : lastId.ok ?? "pg-" + Math.random().toString(36).slice(2, 10);
      if (p.fresh) setLastId((m) => ({ ...m, [p.id]: id, ...(p.id === "ok" ? { ok: id } : {}) }));
      const ev = { id, ...p.ev };
      const body = { key: p.key ?? KEY, events: [ev] };
      const headers: Record<string, string> = { "x-demo-ua": p.ua, "x-demo-ip": "198.51.100.23" };
      if (p.dnt) headers["x-demo-dnt"] = "1";
      const r = await api("/api/collect", body, headers);
      let row = null;
      if (r.data?.accepted) { const g = await api(`/api/event?key=${KEY}&id=${encodeURIComponent(id)}`); row = g.data; }
      setLast({ req: body, status: r.status, res: r.data, row, hdr: `x-demo-ua: ${p.ua.slice(0, 40)}...${p.dnt ? "\nx-demo-dnt: 1 (a browser cannot set the real DNT header)" : ""}` });
      if (p.id === "dupe" && r.data?.duplicates) mark("dedupe");
      refresh();
    } finally { setBusy(false); }
  };

  return (
    <div className="stack">
      <section className="card" data-t="collect">
        <div className="card-h"><h2>One event through the front door</h2><span className="muted">POST /api/collect</span></div>
        <p>Every event passes the same checks before it can touch the warehouse: site key, shape, timestamp window, bot and Do-Not-Track filters, a duplicate window, a per-site rate limit. Try each case; the response says exactly what happened and why.</p>
        <div className="presets">
          {PRESETS.map((p) => <button key={p.id} className="btn" data-preset={p.id} disabled={busy} onClick={() => send(p)}>{p.label}</button>)}
        </div>
        {last ? (
          <div className="grid2" data-t="collect-result">
            <div><h3>Request</h3><pre className="code">{last.hdr + "\n\n" + JSON.stringify(last.req, null, 1)}</pre></div>
            <div>
              <h3>Response <span className={`pill ${last.status < 300 ? "good" : "warn"}`}>HTTP {last.status}</span></h3>
              <pre className="code">{JSON.stringify(last.res, null, 1)}</pre>
              <h3>Row in the warehouse</h3>
              <pre className="code">{last.row ? JSON.stringify(last.row, null, 1) : "Nothing stored for this request."}</pre>
            </div>
          </div>
        ) : <p className="muted">Pick a case above. Suggested order: normal pageview, then the same event again.</p>}
        <p className="muted small">The simulated headers (x-demo-ua, x-demo-ip, x-demo-dnt) exist only so a browser can pretend to be another visitor. Country comes from the event here; in production it is a lookup on the truncated address.</p>
      </section>
      <Privacy mark={mark} />
      <Burst mark={mark} refresh={refresh} />
    </div>
  );
}

function Privacy({ mark }: { mark: (k: string) => void }) {
  const [ip, setIp] = useState("203.0.113.77");
  const [ua, setUa] = useState(UA_MAC);
  const [out, setOut] = useState<any[] | null>(null);
  const run = async () => {
    const d = async (day: string, site = KEY) => (await api("/api/privacy/derive", { ip, ua, day, site })).data;
    const [a, b, c] = await Promise.all([d("2026-12-10"), d("2026-12-11"), d("2026-12-11", "pk_demo_loadtest")]);
    setOut([{ label: "Dec 10, Lumen Notes", ...a }, { label: "Dec 11, same visitor", ...b }, { label: "Dec 11, another site", ...c }]);
    mark("privacy");
  };
  return (
    <section className="card" data-t="privacy">
      <div className="card-h"><h2>Cookieless visitor ids</h2><span className="muted">no cookie, no stored IP, no cross-day link</span></div>
      <p>A visitor id is a hash of a secret salt that changes every UTC day, the site, the IP address truncated to its /24, and the user agent. In production the salt is random, kept for 24 hours and then deleted, so an old id can never be rebuilt; here it is derived from a secret chosen at start so the demo can show another day. The same person gets a different id tomorrow and on another site, so the data cannot follow them, and there is nothing to ask consent for.</p>
      <div className="form">
        <label>IP address<input value={ip} onChange={(e) => setIp(e.target.value)} /></label>
        <label>User agent<input value={ua} onChange={(e) => setUa(e.target.value)} /></label>
        <button className="btn primary" id="derive" onClick={run}>Derive ids</button>
      </div>
      {out && (
        <table className="t" data-t="privacy-result">
          <thead><tr><th>Case</th><th>Daily salt</th><th>IP used</th><th>Visitor id</th></tr></thead>
          <tbody>{out.map((o) => <tr key={o.label}><td>{o.label}</td><td><code>{o.saltPreview}</code></td><td><code>{o.ipUsed}</code></td><td><code>{o.vid}</code></td></tr>)}</tbody>
        </table>
      )}
      {out && <p className="muted small">Stored: {out[0].stored.join(", ")}. Discarded: {out[0].discarded.join(", ")}.</p>}
    </section>
  );
}

function Burst({ mark, refresh }: { mark: (k: string) => void; refresh: () => void }) {
  const [n, setN] = useState(30000);
  const [lossy, setLossy] = useState(true);
  const [state, setState] = useState<any>(null);
  const [running, setRunning] = useState(false);

  const run = async () => {
    setRunning(true); setState({ phase: "sending" });
    const prefix = "b" + Date.now().toString(36) + "-";
    const BATCH = 500, CONC = 6;
    const batches: string[][] = [];
    for (let i = 0; i < n; i += BATCH) batches.push(Array.from({ length: Math.min(BATCH, n - i) }, (_, k) => prefix + (i + k)));
    let next = 0;
    const c = { requests: 0, limited: 0, dupes: 0, lost: 0, accepted: 0, rejected: 0, full: false };
    const t0 = performance.now();
    const post = (ids: string[]) => api("/api/collect", { key: "pk_demo_loadtest", events: ids.map((id, k) => ({ id, type: "pageview", path: ["/", "/pricing", "/docs"][k % 3], country: ["US", "DE", "IN", "GB"][k % 4], release: "2.41.0" })) }, { "x-demo-ua": UA_MAC, "x-demo-ip": `198.51.100.${(ids.length + next) % 250}` });
    const worker = async () => {
      while (next < batches.length) {
        const ids = batches[next++];
        for (let attempt = 0; attempt < 8; attempt++) {
          const r = await post(ids);
          c.requests++;
          if (r.status === 429) { c.limited++; await new Promise((ok) => setTimeout(ok, 400 + attempt * 300)); continue; }
          if (r.status === 507) { c.full = true; return; }
          c.accepted += r.data?.accepted ?? 0; c.dupes += r.data?.duplicates ?? 0; c.rejected += r.data?.rejected?.length ?? 0;
          if (lossy && Math.random() < 0.15) {
            c.lost++;
            for (let again = 0; again < 8; again++) {
              const r2 = await post(ids);
              c.requests++;
              if (r2.status === 429) { c.limited++; await new Promise((ok) => setTimeout(ok, 400 + again * 300)); continue; }
              c.dupes += r2.data?.duplicates ?? 0; c.accepted += r2.data?.accepted ?? 0;
              break;
            }
          }
          break;
        }
        setState({ phase: "sending", sent: Math.min(n, next * BATCH), ...c });
      }
    };
    await Promise.all(Array.from({ length: CONC }, worker));
    const secs = (performance.now() - t0) / 1000;
    const v = await api("/api/ingest/verify", { prefix, sent: n });
    const s = await api("/api/ingest/stats");
    setState({ phase: "done", secs, ...c, ...v.data, srv: s.data });
    setRunning(false); mark("burst"); refresh();
  };

  return (
    <section className="card" data-t="burst">
      <div className="card-h"><h2>Burst test: at-least-once in, exactly-once stored</h2><span className="muted">real HTTP from your browser, load-test sandbox site</span></div>
      <p>Send a burst of events in parallel batches. The server rate-limits per site and answers 429 with Retry-After; the client backs off and retries. With "lose responses" on, 15% of successful requests are treated as lost and sent again, the way a flaky mobile network behaves. Duplicates must be absorbed: the number stored has to equal the number of unique ids sent.</p>
      <div className="form">
        <label>Events<select value={n} onChange={(e) => setN(Number(e.target.value))}><option value={10000}>10,000</option><option value={30000}>30,000</option><option value={60000}>60,000</option></select></label>
        <label className="check"><input type="checkbox" checked={lossy} onChange={(e) => setLossy(e.target.checked)} /> Lose 15% of responses and resend</label>
        <button className="btn primary" id="burst" disabled={running} onClick={run}>{running ? "Sending..." : "Run burst"}</button>
      </div>
      {state && (
        <div className="tiles" data-t="burst-result">
          <div className="tile"><span className="k">Requests</span><b>{nf(state.requests ?? 0)}</b><span className="muted">{nf(state.limited ?? 0)} answered 429 and retried, {nf(state.lost ?? 0)} resent after a "lost" response</span></div>
          <div className="tile"><span className="k">Duplicates absorbed</span><b>{nf(state.dupes ?? 0)}</b><span className="muted">same id seen inside the 10 minute window</span></div>
          {state.phase === "done" && <>
            <div className="tile"><span className="k">Stored vs unique sent</span><b className={state.stored === state.sent ? "good-t" : "bad-t"}>{nf(state.stored)} / {nf(state.sent)}</b><span className="muted">{state.stored === state.sent ? "Exactly once." : state.full ? "Sandbox full: reset the demo." : "Mismatch."}</span></div>
            <div className="tile"><span className="k">Client throughput</span><b>{nf(state.sent / state.secs)}/s</b><span className="muted">{state.secs.toFixed(1)} s end to end, with backoff</span></div>
            <div className="tile"><span className="k">Warehouse flushes</span><b>{nf(state.srv.flushes)}</b><span className="muted">largest batch {nf(state.srv.maxBatch)} rows, last flush {state.srv.flushMs} ms</span></div>
          </>}
          {state.phase === "sending" && <div className="tile"><span className="k">Progress</span><b>{nf(state.sent ?? 0)} / {nf(n)}</b></div>}
        </div>
      )}
    </section>
  );
}
