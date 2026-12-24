import { useEffect, useRef, useState } from "react";
import { call } from "./core";
import type { Check, Sample, Settings } from "./types";
import { decisionText } from "./view";

const ACTION = { hold: "Held", repair: "Repaired", note: "Sent as it is" };

export function CheckPanel({ s, resetCount }: { s: Settings; resetCount: number }) {
  const [samples, setSamples] = useState<Sample[]>([]);
  const [pick, setPick] = useState(1);
  const [body, setBody] = useState("");
  const [ads, setAds] = useState("");
  const [result, setResult] = useState<{ check: Check; now: number; sent: string } | null>(null);
  const [error, setError] = useState("");
  const turn = useRef(0);

  useEffect(() => {
    turn.current++;
    void call<{ samples: Sample[] }>("samples", {}).then(({ data }) => {
      setSamples(data.samples);
      setPick(1);
      setBody(data.samples[1].body);
      setAds("");
      setResult(null);
      setError("");
    }).catch(() => undefined);
  }, [resetCount]);

  async function run() {
    const mine = ++turn.current;
    try {
      const { data } = await call<Check>("check", { params: s, request: body, appAds: ads });
      if (mine !== turn.current) return;
      setResult({ check: data, now: s.now, sent: body });
      setError("");
    } catch (e) {
      if (mine !== turn.current) return;
      setResult(null);
      setError((e as Error).message);
    }
  }
  function choose(i: number) {
    turn.current++;
    setPick(i);
    setBody(samples[i].body);
    setAds("");
    setResult(null);
    setError("");
  }
  const c = result?.check;
  const stale = result && (result.now !== s.now || result.sent !== body);

  return (
    <section>
      <h2>Check one request</h2>
      <p>Load an example or paste your own OpenRTB 2.6 request. You see each fault with who can fix it, what would leave the exchange, and which buyer would get it at this minute.</p>
      <div className="two">
        <div>
          <label>Example
            <select value={pick} onChange={(e) => choose(Number(e.target.value))}>
              {samples.map((x, i) => <option key={x.title} value={i}>{x.title}</option>)}
            </select>
          </label>
          <label>Bid request
            <textarea spellCheck={false} rows={18} value={body} onChange={(e) => setBody(e.target.value)} />
          </label>
          <details>
            <summary>Use another app-ads.txt</summary>
            <label>app-ads.txt
              <textarea spellCheck={false} rows={4} value={ads} placeholder={c?.appAds || "exchange.example, p-1001, DIRECT"} onChange={(e) => setAds(e.target.value)} />
            </label>
            <p className="muted small">Left empty, the file of the app's own developer is used.</p>
          </details>
          <button className="primary" onClick={() => void run()}>Check request</button>
        </div>
        <div aria-live="polite">
          {error && <p className="error">{error}</p>}
          {!c && !error && <p className="muted">Press <b>Check request</b> to see the verdict here.</p>}
          {c && (
            <>
              {stale && <p className="muted small">This answer is from before your last change. Check again.</p>}
              <h3>{c.hold ? "Held: no buyer gets this request" : c.findings.length ? "May be sent, with findings" : "Clean: may be sent as it is"}</h3>
              <p className="muted">{c.app ? `${c.app}. ` : ""}{c.segment}.</p>
              <ul className="findings">
                {c.findings.map((f, i) => (
                  <li key={i} className={f.action}>
                    <div><b>{ACTION[f.action]}</b> <code>{f.code}</code></div>
                    <div>{f.text}</div>
                    <div className="muted small"><code>{f.path}</code> Fix at the source: {f.owner}</div>
                  </li>
                ))}
              </ul>
              <h3>Who gets it at minute {result.now}</h3>
              <dl>
                {c.buyers.map((b) => <div key={b.buyer}><dt>{b.buyer}</dt><dd>{decisionText(b)}</dd></div>)}
              </dl>
              {!c.hold && <details open={c.findings.some((f) => f.action === "repair")}><summary>Outgoing request</summary><pre>{JSON.stringify(c.outgoing, null, 2)}</pre></details>}
            </>
          )}
        </div>
      </div>
    </section>
  );
}
