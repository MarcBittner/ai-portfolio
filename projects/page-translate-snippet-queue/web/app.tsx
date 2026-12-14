import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";

type Tr = { text: string; provider: string; status: "done" | "edited" | "failed"; attempts: number; error?: string };
type Status = {
  phrases: { id: string; text: string }[];
  langs: Record<string, Record<string, Tr>>;
  queue: Record<string, number>;
  faults: { slowFirstTry: boolean; dropsPlaceholders: boolean };
  feed: { at: number; line: string }[];
  apiKey: string;
};
const NAMES: Record<string, string> = { es: "Spanish", de: "German", fr: "French" };

async function api(path: string, method = "GET", body?: unknown) {
  const key = "demo-public-key";
  const r = await fetch(`/api/v1/${path}`, {
    method,
    headers: { "x-api-key": key, "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return { status: r.status, data: await r.json() };
}

function App() {
  const [s, setS] = useState<Status | null>(null);
  const [site, setSite] = useState("en");
  const [msg, setMsg] = useState("");
  const [edit, setEdit] = useState<{ lang: string; id: string; text: string } | null>(null);
  const frame = useRef<HTMLIFrameElement>(null);

  const refresh = useCallback(async () => setS((await api("status")).data), []);
  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 1000);
    return () => clearInterval(t);
  }, [refresh]);

  const sdk = () => (frame.current?.contentWindow as any)?.Localize;
  const busy = s ? s.queue.waiting + s.queue.active + s.queue.delayed : 0;

  const translate = async (lang: string) => {
    const r = await api("jobs", "POST", { lang });
    setMsg(r.data.queued ? `Queued ${r.data.queued} jobs for ${NAMES[lang]}.` : `Nothing to do for ${NAMES[lang]}.`);
    refresh();
  };
  const show = async (lang: string) => {
    const L = sdk();
    if (!L) return setMsg("The page has not loaded the snippet yet.");
    const r = await L.setLanguage(lang);
    setSite(lang);
    setMsg(lang === "en" ? "Page back in English." : `Page translated in place: ${r.translated} phrases, ${r.missing} left in English.`);
  };
  const addPhrase = async () => {
    const doc = frame.current?.contentDocument;
    const el = doc?.getElementById("extra");
    if (!doc || !el) return;
    el.innerHTML = `<p data-vars='{"amount":"$40"}'>Free shipping on orders over $40</p>`;
    el.hidden = false;
    await sdk().collect();
    setMsg("The page gained a new line. The snippet collected it; translate again to queue it.");
    refresh();
  };
  const fault = async (k: "slowFirstTry" | "dropsPlaceholders", v: boolean) => {
    await api("faults", "POST", { [k]: v });
    refresh();
  };
  const reset = async () => {
    await api("reset", "POST");
    frame.current?.contentWindow?.location.reload();
    setSite("en");
    setMsg("Reset. The snippet re-collects the page when it reloads.");
  };
  const save = async () => {
    if (!edit) return;
    const r = await api(`translations/${edit.lang}/${edit.id}`, "PUT", { text: edit.text });
    setMsg(r.status === 200 ? "Saved. Your edit is what the page delivers now." : `Refused: ${r.data.error}`);
    if (r.status === 200) setEdit(null);
    refresh();
  };

  if (!s) return <div className="card">Loading</div>;
  const q = s.queue;
  return (
    <>
      <div className="top">
        <h1>Page translation: snippet, queue, dashboard</h1>
        <p>A customer's store page loads one script tag. Phrases flow to the API, queued jobs translate them, the page changes in place. All data is made up.</p>
      </div>
      <div className="grid">
        <div>
          <div className="card">
            <h2>Try it (about three minutes)</h2>
            <ol>
              <li>The page on the right collected its own phrases through the snippet. Press <b>Translate to Spanish</b>, then <b>Show page in Spanish</b>.</li>
              <li>Tick <b>Provider times out on the first try</b>, translate German, and watch attempts reach 2 in the table.</li>
              <li>Tick <b>Provider drops a placeholder</b> and translate French. The validator refuses {"{count}"} without its token, retries, and the job lands in failed. Edit it by hand to fix.</li>
              <li><b>Add a new line to the page</b> and translate Spanish again: this one has no glossary entry, so the model answers and is labelled.</li>
            </ol>
          </div>
          <div className="card">
            <div className="row">
              {Object.keys(NAMES).map((l) => (
                <button key={l} onClick={() => translate(l)}>Translate to {NAMES[l]}</button>
              ))}
              <button className="alt" onClick={addPhrase}>Add a new line to the page</button>
              <button className="alt" onClick={reset}>Reset</button>
            </div>
            <div className="row">
              <label><input type="checkbox" checked={s.faults.slowFirstTry} onChange={(e) => fault("slowFirstTry", e.target.checked)} /> Provider times out on the first try</label>
              <label><input type="checkbox" checked={s.faults.dropsPlaceholders} onChange={(e) => fault("dropsPlaceholders", e.target.checked)} /> Provider drops a placeholder</label>
            </div>
            <div className="small" data-testid="msg">{msg}</div>
          </div>
          <div className="card">
            <h2>Phrases ({s.phrases.length})</h2>
            <table>
              <thead><tr><th>Source</th>{Object.keys(NAMES).map((l) => <th key={l}>{NAMES[l]}</th>)}</tr></thead>
              <tbody>
                {s.phrases.map((p) => (
                  <tr key={p.id}>
                    <td>{p.text}</td>
                    {Object.keys(NAMES).map((l) => {
                      const t = s.langs[l]?.[p.id];
                      return (
                        <td key={l}>
                          {t ? (
                            <>
                              <span className={`chip ${t.status}`}>{t.status}</span> {t.text}
                              <div className="small">{t.status === "failed" ? t.error : `${t.provider}, attempts ${t.attempts}`}</div>
                              <button className="alt" style={{ padding: "0 6px", fontSize: 12 }} onClick={() => setEdit({ lang: l, id: p.id, text: t.text })}>edit</button>
                            </>
                          ) : (
                            <span className="small">-</span>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
            {edit && (
              <div className="row" style={{ marginTop: 8 }}>
                <input type="text" value={edit.text} onChange={(e) => setEdit({ ...edit, text: e.target.value })} aria-label="translation text" />
                <button onClick={save}>Save</button>
                <button className="alt" onClick={() => setEdit(null)}>Cancel</button>
              </div>
            )}
          </div>
        </div>
        <div>
          <div className="card">
            <h2>Customer page (loads the snippet)</h2>
            <div className="row">
              <button className="alt" onClick={() => show("en")}>English</button>
              {Object.keys(NAMES).map((l) => (
                <button key={l} className="alt" onClick={() => show(l)}>Show page in {NAMES[l]}</button>
              ))}
            </div>
            <iframe ref={frame} src="/site" title="customer page" />
            <div className="small">Snippet tag: <code>{`<script src="/snippet.js" data-key="${s.apiKey}">`}</code></div>
          </div>
          <div className="card">
            <h2>Queue (BullMQ on Redis)</h2>
            <div data-testid="queue">
              waiting {q.waiting} · active {q.active} · retrying {q.delayed} · completed {q.completed} · failed {q.failed}
              {busy > 0 ? " · working" : ""}
            </div>
          </div>
          <div className="card feed">
            <h2>#localization feed</h2>
            {s.feed.length === 0 && <div className="small">Nothing yet.</div>}
            {s.feed.map((f) => <div key={f.at + f.line}>{f.line}</div>)}
          </div>
        </div>
      </div>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
