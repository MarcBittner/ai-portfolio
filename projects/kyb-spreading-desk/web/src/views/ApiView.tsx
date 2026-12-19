import { useEffect, useState } from "react";
import { call, ok, Reply } from "../api";
import { useApp } from "../ctx";
import type { Delivery } from "../types";
import { Btn, Card, Code } from "../ui";

export default function ApiView() {
  const { boot, mark, reload, toast } = useApp();
  const [body, setBody] = useState("");
  const [key, setKey] = useState("order-4417");
  const [last, setLast] = useState<Reply<unknown> | null>(null);
  const [hooks, setHooks] = useState<Delivery[]>([]);
  const [sink, setSink] = useState(boot.sink_mode);

  const loadHooks = async () => { const r = await ok<{ deliveries: Delivery[]; sink_mode: string }>("GET", "/webhooks"); setHooks(r.deliveries); setSink(r.sink_mode); };
  useEffect(() => {
    ok<unknown>("GET", "/samples/case").then((s) => setBody(JSON.stringify(s, null, 2)));
    loadHooks();
  }, []);

  const send = async () => {
    let parsed: unknown;
    try { parsed = JSON.parse(body); } catch { toast("The body is not valid JSON."); return; }
    const r = await call("POST", "/cases", parsed, { ...(key ? { "Idempotency-Key": key } : {}), Authorization: `Bearer ${boot.demo_key}` });
    setLast(r); mark("w6"); await loadHooks(); await reload();
  };
  const setMode = async (mode: string) => { await ok("POST", "/webhooks/sink", { mode }); setSink(mode); };
  const ping = async (tamper: boolean) => { await ok("POST", "/webhooks/test", { tamper }); await loadHooks(); };
  const redeliver = async (id: string) => { await ok("POST", `/webhooks/${id}/redeliver`); await loadHooks(); };

  const curl = `curl -X POST ${location.origin}/api/v1/cases \\\n  -H "Authorization: Bearer ${boot.demo_key}" \\\n  -H "Idempotency-Key: ${key}" \\\n  -H "Content-Type: application/json" \\\n  -d @case.json`;
  const verify = `import hmac, hashlib\n\ndef verify(header: str, body: str, secret: str) -> bool:\n    parts = dict(p.split("=", 1) for p in header.split(","))\n    want = hmac.new(secret.encode(), f"{parts['t']}.{body}".encode(), hashlib.sha256).hexdigest()\n    return hmac.compare_digest(want, parts["v1"])`;

  return (
    <div className="two wide-l">
      <div>
        <Card title="POST /api/v1/cases" aside={<a href="/docs" target="_blank" rel="noreferrer">OpenAPI</a>}>
          <p className="hint">The same route the app uses. Create a case with its statements, the workflow runs, and a <code>case.screened</code> webhook is sent. The body below is a ready applicant, Maple Street Coffee Roasters.</p>
          <label className="field col"><span>Idempotency-Key</span><input value={key} onChange={(e) => setKey(e.target.value)} aria-label="Idempotency-Key" /></label>
          <textarea className="json" value={body} onChange={(e) => setBody(e.target.value)} aria-label="Request body" spellCheck={false} />
          <div className="row"><Btn kind="primary" onClick={send} testid="send">Send request</Btn><small className="hint">Send it twice with the same key: the second answer is a replay, not a second case.</small></div>
          {last && (
            <div className="resp" data-testid="resp">
              <div><span className={`chip sm ${last.status < 300 ? "good" : "bad"}`}>HTTP {last.status}</span> <small>{last.ms} ms</small>{last.headers["idempotent-replay"] && <span className="chip hold sm">Idempotent-Replay: true</span>}</div>
              <Code>{JSON.stringify(last.data, null, 2)}</Code>
            </div>
          )}
          <details><summary>As curl</summary><Code>{curl}</Code></details>
        </Card>
      </div>
      <div>
        <Card title="Webhook receiver" aside={<small>signed with HMAC-SHA256</small>}>
          <p className="hint">The receiver is built in. Make it flaky or down and watch retries with backoff end in delivery or a dead letter. A body changed after signing is refused.</p>
          <div className="seg" role="radiogroup" aria-label="Receiver behaviour">
            {[["ok", "Healthy"], ["flaky", "Fails twice, then works"], ["down", "Down"]].map(([m, l]) => <button key={m} role="radio" aria-checked={sink === m} className={sink === m ? "on" : ""} onClick={() => setMode(m)} data-testid={`sink-${m}`}>{l}</button>)}
          </div>
          <div className="row"><Btn onClick={() => ping(false)} testid="ping">Send test event</Btn><Btn onClick={() => ping(true)} testid="tamper">Send a tampered event</Btn></div>
          <div className="dels">
            {hooks.length === 0 && <p className="empty">No events yet. Send a request or a test event.</p>}
            {hooks.slice(0, 6).map((h) => (
              <div className="del" key={h.delivery} data-testid="delivery">
                <div className="del-h"><b>{h.event}</b><small>{h.case_id}</small><span className={`chip sm ${h.status === "delivered" ? "good" : h.status === "rejected" ? "bad" : "hold"}`}>{h.status}</span></div>
                <ol className="att">{h.attempts.map((a) => <li key={a.attempt} className={a.code === 200 ? "okk" : "nok"}>try {a.attempt}: HTTP {a.code}, {a.note}{a.backoff_s ? `, retry in ${a.backoff_s}s` : ""}</li>)}</ol>
                <details><summary>Payload and signature</summary><Code>{h.body}</Code></details>
                {h.status === "dead-letter" && <Btn kind="sm" onClick={() => redeliver(h.delivery)}>Redeliver</Btn>}
              </div>
            ))}
          </div>
          <details><summary>Verify a signature</summary><p className="hint">Header <code>X-Kyb-Signature: t=…,v1=…</code>. Secret for this demo: <code>{boot.webhook_secret}</code></p><Code>{verify}</Code></details>
        </Card>
      </div>
    </div>
  );
}
