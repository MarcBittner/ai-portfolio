import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

const KEY = "dk_atlas_live_7f3c92";

interface ApiKey { key: string; tenantId: string; tenantName: string; scopes: string[] }
interface Delivery { id: string; customerRef: string; dropoff: { address: string }; serviceLevel: string; status: string; createdAt: string }
interface Endpoint { id: string; url: string; events: string[]; active: boolean; receiverMode: "up" | "down"; secretPreview: string }
interface Attempt { number: number; at: string; httpStatus: number | null; ok: boolean; outcome: string }
interface WebhookEvent { id: string; type: string; deliveryId: string; status: string; attempts: Attempt[]; nextAttemptAt: string | null; payload: string; lastSignature: string | null }
interface ReceiverRecord { at: string; eventId: string; attempt: number; httpStatus: number; signatureValid: boolean; duplicate: boolean; outcome: string }
interface GoLiveItem { id: string; stage: string; title: string; detail: string; owner: string; signedBy: string | null; signedAt: string | null }
interface DemoState {
  clock: string;
  eventTypes: string[];
  backoffSeconds: number[];
  maxAttempts: number;
  toleranceSeconds: number;
  keys: ApiKey[];
  endpoints: Endpoint[];
  deliveries: Delivery[];
  events: WebhookEvent[];
  receiverLog: ReceiverRecord[];
  goLive: GoLiveItem[];
  goLiveReady: boolean;
  metrics: Record<string, number>;
}
interface VerifyResult { ok: boolean; reason: string; header: string; body: string; checkedAt: string }
interface OpenApiDoc { paths: Record<string, Record<string, { summary?: string; description?: string }>> }

const NEXT: Record<string, string[]> = {
  requested: ["accepted", "failed"],
  accepted: ["en_route", "failed"],
  en_route: ["delivered", "failed"],
  delivered: [],
  failed: [],
};

async function api(path: string, init: RequestInit = {}, auth = false): Promise<{ status: number; body: unknown }> {
  const headers: Record<string, string> = { "content-type": "application/json", ...(init.headers as Record<string, string> | undefined) };
  if (auth) headers.authorization = `Bearer ${KEY}`;
  const res = await fetch(path, { ...init, headers });
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  return { status: res.status, body };
}

function App() {
  const [state, setState] = useState<DemoState | null>(null);
  const [last, setLast] = useState<string>("");
  const [openapi, setOpenapi] = useState<OpenApiDoc | null>(null);
  const [hookUrl, setHookUrl] = useState("https://hooks.atlas-retail.example/deliveries");
  const [hookEvents, setHookEvents] = useState<Record<string, boolean>>({ "delivery.created": true, "delivery.status_changed": true });
  const [secret, setSecret] = useState<string | null>(null);
  const [customerRef, setCustomerRef] = useState("order-1042");
  const [pickup, setPickup] = useState("400 Market St, San Francisco, CA");
  const [dropoff, setDropoff] = useState("88 King St, San Francisco, CA");
  const [itemName, setItemName] = useState("Insulated jacket");
  const [qty, setQty] = useState("2");
  const [idemKey, setIdemKey] = useState("order-1042-create");
  const [eventId, setEventId] = useState("");
  const [verify, setVerify] = useState<VerifyResult | null>(null);
  const [signer, setSigner] = useState("Dana Reyes");
  const [busy, setBusy] = useState(false);

  const refresh = async () => {
    const r = await api("/api/demo");
    const s = r.body as DemoState;
    setState(s);
    setEventId((cur) => (cur && s.events.some((e) => e.id === cur) ? cur : s.events[s.events.length - 1]?.id ?? ""));
  };

  useEffect(() => {
    void refresh();
    void api("/openapi.json").then((r) => setOpenapi(r.body as OpenApiDoc));
  }, []);

  const run = async (label: string, fn: () => Promise<{ status: number; body: unknown }>) => {
    setBusy(true);
    try {
      const r = await fn();
      setLast(`${label} → HTTP ${r.status}\n${JSON.stringify(r.body, null, 2)}`);
      return r;
    } finally {
      setBusy(false);
      void refresh();
    }
  };

  const deliveryBody = (dropoffAddress = dropoff) => ({
    customerRef,
    pickup: { address: pickup },
    dropoff: { address: dropoffAddress },
    items: [{ name: itemName, quantity: Number(qty) }],
    serviceLevel: "express",
  });

  const createEndpoint = () =>
    run("POST /v1/webhook-endpoints", async () => {
      const r = await api(
        "/v1/webhook-endpoints",
        { method: "POST", body: JSON.stringify({ url: hookUrl, events: Object.keys(hookEvents).filter((k) => hookEvents[k]) }) },
        true,
      );
      const body = r.body as { secret?: string };
      if (r.status === 201 && body.secret) setSecret(body.secret);
      return r;
    });

  const createDelivery = (dropoffAddress = dropoff, key = idemKey) =>
    run(`POST /v1/deliveries (Idempotency-Key: ${key})`, () =>
      api("/v1/deliveries", { method: "POST", headers: { "idempotency-key": key }, body: JSON.stringify(deliveryBody(dropoffAddress)) }, true),
    );

  const verifyEvent = (tamperBody: boolean) =>
    run(tamperBody ? "POST /api/verify (tampered body)" : "POST /api/verify (genuine)", async () => {
      const r = await api("/api/verify", { method: "POST", body: JSON.stringify({ eventId, tamperBody }) });
      setVerify(r.body as VerifyResult);
      return r;
    });

  const advance = (seconds: number) => run(`POST /api/clock/advance ${seconds}s`, () => api("/api/clock/advance", { method: "POST", body: JSON.stringify({ seconds }) }));

  const firstEndpoint = state?.endpoints[0];
  const toggleReceiver = () => {
    if (!firstEndpoint) return;
    const next = firstEndpoint.receiverMode === "up" ? "down" : "up";
    void run(`PATCH /v1/webhook-endpoints/${firstEndpoint.id} receiverMode=${next}`, () =>
      api(`/v1/webhook-endpoints/${firstEndpoint.id}`, { method: "PATCH", body: JSON.stringify({ receiverMode: next }) }, true),
    );
  };

  const replay = (id: string) => run(`POST /v1/webhook-events/${id}/replay`, () => api(`/v1/webhook-events/${id}/replay`, { method: "POST" }, true));
  const setStatus = (id: string, status: string) => run(`POST /v1/deliveries/${id}/status → ${status}`, () => api(`/v1/deliveries/${id}/status`, { method: "POST", body: JSON.stringify({ status }) }, true));
  const sign = (itemId: string) => run(`POST /api/golive/sign ${itemId}`, () => api("/api/golive/sign", { method: "POST", body: JSON.stringify({ itemId, signer }) }));

  if (!state) return <main><p>Loading…</p></main>;
  const signedCount = state.goLive.filter((i) => i.signedBy).length;

  return (
    <>
      <h1>Delivery API &amp; webhook integration console</h1>
      <p className="mut">
        Enterprise retailer integrations end to end: create deliveries over a REST API, sign and verify webhooks, watch
        retries and dead-letter recovery, and take an integration from scoping to go-live with Product, Success, and
        customer engineering. All data is made up; the customer endpoint is simulated inside this service.
      </p>

      <div className="card">
        <div className="row">
          <strong>Platform clock</strong> <span className="pill">{state.clock.replace("T", " ").replace(".000Z", " UTC")}</span>
          <button onClick={() => advance(30)} disabled={busy}>Advance 30s</button>
          <button onClick={() => advance(120)} disabled={busy}>Advance 2m</button>
          <button onClick={() => advance(600)} disabled={busy}>Advance 10m</button>
          <span className="tag">Retry waits: {state.backoffSeconds.join("s, ")}s · dead letter after {state.maxAttempts} failed attempts · signature tolerance {state.toleranceSeconds}s</span>
        </div>
        <div className="row tag">
          Demo API keys: {state.keys.map((k) => <code key={k.key}>{k.tenantName}: {k.key}</code>)}
        </div>
      </div>

      <div className="card">
        <h2>1 · Subscribe the customer&rsquo;s webhook endpoint</h2>
        <p className="mut">The retailer registers an HTTPS endpoint and the events it wants. The signing secret is shown once.</p>
        <div className="row">
          <label>Endpoint URL<input value={hookUrl} onChange={(e) => setHookUrl(e.target.value)} style={{ minWidth: 340 }} /></label>
          {state.eventTypes.map((t) => (
            <label key={t} style={{ flexDirection: "row", alignItems: "center", gap: 5 }}>
              <input type="checkbox" checked={Boolean(hookEvents[t])} onChange={(e) => setHookEvents({ ...hookEvents, [t]: e.target.checked })} /> {t}
            </label>
          ))}
          <button className="go" onClick={() => void createEndpoint()} disabled={busy}>Create endpoint</button>
        </div>
        {secret && <p className="warn">Signing secret (shown once): <code id="secret">{secret}</code></p>}
        {state.endpoints.length > 0 && (
          <table>
            <thead><tr><th>Id</th><th>URL</th><th>Events</th><th>Secret</th><th>Customer endpoint</th></tr></thead>
            <tbody>
              {state.endpoints.map((e) => (
                <tr key={e.id}>
                  <td>{e.id}</td><td>{e.url}</td><td>{e.events.join(", ")}</td><td>{e.secretPreview}</td>
                  <td><span className={e.receiverMode === "up" ? "ok" : "no"}>{e.receiverMode === "up" ? "up (200)" : "down (503)"}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card">
        <h2>2 · Create a delivery — idempotent by key</h2>
        <p className="mut">
          Send the same <code>Idempotency-Key</code> and body twice: the second call returns the original delivery with HTTP 200 and
          <code> replayed: true</code>. Reuse the key with a different body: HTTP 409. There is still one delivery.
        </p>
        <div className="row">
          <label>Idempotency-Key<input value={idemKey} onChange={(e) => setIdemKey(e.target.value)} /></label>
          <label>customerRef<input value={customerRef} onChange={(e) => setCustomerRef(e.target.value)} /></label>
          <label>Pickup<input value={pickup} onChange={(e) => setPickup(e.target.value)} style={{ minWidth: 240 }} /></label>
          <label>Dropoff<input value={dropoff} onChange={(e) => setDropoff(e.target.value)} style={{ minWidth: 240 }} /></label>
          <label>Item<input value={itemName} onChange={(e) => setItemName(e.target.value)} /></label>
          <label>Qty<input value={qty} onChange={(e) => setQty(e.target.value)} style={{ width: 60 }} /></label>
        </div>
        <div className="row">
          <button className="go" onClick={() => void createDelivery()} disabled={busy}>Create delivery</button>
          <button onClick={() => void createDelivery()} disabled={busy}>Send the same request again</button>
          <button onClick={() => void createDelivery(dropoff + " (changed)")} disabled={busy}>Same key, different body</button>
          <span className="tag">Deliveries stored: {state.deliveries.length}</span>
        </div>
        {state.deliveries.length > 0 && (
          <table>
            <thead><tr><th>Id</th><th>customerRef</th><th>Dropoff</th><th>Service</th><th>Status</th></tr></thead>
            <tbody>{[...state.deliveries].reverse().map((d) => <tr key={d.id}><td>{d.id}</td><td>{d.customerRef}</td><td>{d.dropoff.address}</td><td>{d.serviceLevel}</td><td>{d.status}</td></tr>)}</tbody>
          </table>
        )}
      </div>

      <div className="cols">
        <div className="card">
          <h2>3 · Signed webhooks — verify the signature</h2>
          <p className="mut">
            Each delivery is sent to the subscribed endpoint with <code>X-Delivery-Signature: t=&lt;unix seconds&gt;,v1=&lt;hex HMAC-SHA256 of &quot;t.body&quot;&gt;</code>.
            Verify the genuine request, then see a tampered body or a stale timestamp rejected.
          </p>
          {state.events.length === 0 ? (
            <p className="tag">Create an endpoint in step 1, then create a delivery in step 2.</p>
          ) : (
            <>
              <div className="row">
                <select value={eventId} onChange={(e) => setEventId(e.target.value)}>
                  {[...state.events].reverse().map((e) => <option key={e.id} value={e.id}>{e.id} · {e.type} · {e.status}</option>)}
                </select>
                <button className="go" onClick={() => void verifyEvent(false)} disabled={busy}>Verify genuine signature</button>
                <button onClick={() => void verifyEvent(true)} disabled={busy}>Verify a tampered body</button>
              </div>
              {(() => {
                const ev = state.events.find((e) => e.id === eventId);
                return ev ? (
                  <>
                    <p className="tag">Header sent</p>
                    <pre>{ev.lastSignature ?? "(not sent yet)"}</pre>
                    <p className="tag">Raw body</p>
                    <pre>{ev.payload}</pre>
                  </>
                ) : null;
              })()}
              {verify && (
                <p className={verify.ok ? "ok" : "no"}>
                  {verify.ok ? "Signature valid" : `Rejected: ${verify.reason}`} (checked at {verify.checkedAt.replace("T", " ").replace(".000Z", " UTC")})
                </p>
              )}
            </>
          )}
        </div>

        <div className="card">
          <h2>4 · Failure, retries and the dead-letter queue</h2>
          <p className="mut">
            Take the customer endpoint down, create a delivery, and advance the clock. Failed attempts wait{" "}
            {state.backoffSeconds.join("s then ")}s; after {state.maxAttempts} failures the event is dead-lettered. Bring the
            endpoint back and replay. Retries keep the same <code>X-Delivery-Event-Id</code>, so the consumer can de-duplicate.
          </p>
          <div className="row">
            <button onClick={toggleReceiver} disabled={busy || !firstEndpoint}>
              {firstEndpoint ? (firstEndpoint.receiverMode === "up" ? "Take customer endpoint down (503)" : "Bring customer endpoint up (200)") : "Create an endpoint first"}
            </button>
            {firstEndpoint && <span className={firstEndpoint.receiverMode === "up" ? "ok" : "no"}>Endpoint is {firstEndpoint.receiverMode}</span>}
          </div>
          {state.events.length > 0 && (
            <table>
              <thead><tr><th>Event</th><th>Status</th><th>Attempts</th><th>Next retry</th><th></th></tr></thead>
              <tbody>
                {[...state.events].reverse().map((e) => (
                  <tr key={e.id}>
                    <td>{e.id}<div className="tag">{e.type} · {e.deliveryId}</div></td>
                    <td><span className={`pill ${e.status}`}>{e.status}</span></td>
                    <td>{e.attempts.map((a) => <div key={a.number} className="tag">#{a.number} {a.httpStatus} {a.outcome}</div>)}</td>
                    <td>{e.nextAttemptAt ? e.nextAttemptAt.replace("T", " ").replace(".000Z", " UTC") : "—"}</td>
                    <td>
                      {(e.status === "dead_letter" || e.status === "delivered") && (
                        <button onClick={() => void replay(e.id)} disabled={busy}>{e.status === "dead_letter" ? "Replay from dead-letter" : "Resend (dedupe check)"}</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {state.receiverLog.length > 0 && (
            <>
              <h3>Customer endpoint received</h3>
              <table>
                <thead><tr><th>At</th><th>Event</th><th>Attempt</th><th>HTTP</th><th>Outcome</th></tr></thead>
                <tbody>
                  {state.receiverLog.slice(-8).map((r, i) => (
                    <tr key={i}><td className="tag">{r.at.replace("T", " ").replace(".000Z", "")}</td><td>{r.eventId}</td><td>#{r.attempt}</td><td>{r.httpStatus}</td><td>{r.outcome}{r.duplicate ? " (duplicate id)" : ""}</td></tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>
      </div>

      <div className="card">
        <h2>5 · Move a delivery through its statuses</h2>
        <p className="mut">Only valid transitions are accepted; any other move returns 409 <code>invalid_transition</code>. Each accepted move emits <code>delivery.status_changed</code>.</p>
        {state.deliveries.length === 0 ? <p className="tag">Create a delivery in step 2 first.</p> : (
          <table>
            <thead><tr><th>Delivery</th><th>Status</th><th>Move to</th></tr></thead>
            <tbody>
              {[...state.deliveries].reverse().map((d) => (
                <tr key={d.id}>
                  <td>{d.id} <span className="tag">{d.customerRef}</span></td>
                  <td>{d.status}</td>
                  <td>
                    {NEXT[d.status]?.map((s) => <button key={s} style={{ marginRight: 6 }} onClick={() => void setStatus(d.id, s)} disabled={busy}>{s}</button>)}
                    {d.status === "requested" && <button onClick={() => void setStatus(d.id, "delivered")} disabled={busy}>try skipping to delivered (409)</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card">
        <h2>6 · Go-live readiness board (scoping → build → launch)</h2>
        <p className="mut">The integration lead tracks every sign-off with its owner across Product, Customer Success, and customer engineering. The go-live gate opens only when every item is signed.</p>
        <div className="row">
          <label>Signing as<input value={signer} onChange={(e) => setSigner(e.target.value)} /></label>
          <button onClick={() => void run("POST /api/golive/reset", () => api("/api/golive/reset", { method: "POST" }))} disabled={busy}>Reset board</button>
        </div>
        <div className={`banner ${state.goLiveReady ? "ok" : "no"}`}>
          {state.goLiveReady ? "READY FOR GO-LIVE — all sign-offs recorded" : `BLOCKED — ${signedCount} of ${state.goLive.length} sign-offs`}
        </div>
        {["scoping", "build", "launch"].map((stage) => (
          <div key={stage}>
            <h3>{stage}</h3>
            <table>
              <thead><tr><th>Item</th><th>Owner</th><th>Sign-off</th></tr></thead>
              <tbody>
                {state.goLive.filter((i) => i.stage === stage).map((i) => (
                  <tr key={i.id}>
                    <td><strong>{i.title}</strong><div className="tag">{i.detail}</div></td>
                    <td>{i.owner}</td>
                    <td>
                      {i.signedBy ? (
                        <span className="ok">✓ {i.signedBy} · {i.signedAt?.replace("T", " ").replace(".000Z", " UTC")}</span>
                      ) : (
                        <button onClick={() => void sign(i.id)} disabled={busy}>Sign off</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </div>

      <div className="card">
        <h2>7 · API reference</h2>
        <p className="mut">The contract is published as OpenAPI 3.1 at <a href="/openapi.json">/openapi.json</a>, including the webhook signature, retry and error contract.</p>
        {openapi ? (
          <table>
            <thead><tr><th>Method</th><th>Path</th><th>Summary</th></tr></thead>
            <tbody>
              {Object.entries(openapi.paths).flatMap(([path, ops]) =>
                Object.entries(ops).map(([method, op]) => (
                  <tr key={`${method} ${path}`}><td><code>{method.toUpperCase()}</code></td><td><code>{path}</code></td><td>{op.summary}</td></tr>
                )),
              )}
            </tbody>
          </table>
        ) : <p className="tag">Loading OpenAPI document…</p>}
        <pre>{`curl -X POST $BASE/v1/deliveries \\
  -H "Authorization: Bearer ${KEY}" \\
  -H "Idempotency-Key: order-1042-create" \\
  -H "Content-Type: application/json" \\
  -d '{"customerRef":"order-1042","pickup":{"address":"400 Market St"},"dropoff":{"address":"88 King St"},"items":[{"name":"Insulated jacket","quantity":2}]}'`}</pre>
        <p className="tag">Metrics: {Object.entries(state.metrics).map(([k, v]) => `${k} ${v}`).join(" · ")}</p>
      </div>

      <div className="card">
        <h2>Last API call</h2>
        <pre>{last || "(no calls yet)"}</pre>
      </div>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
