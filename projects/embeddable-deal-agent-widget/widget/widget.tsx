import { useEffect, useRef, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { CSS } from "./styles.ts";

type Item =
  | { kind: "user" | "answer" | "meta" | "warn"; text: string }
  | { kind: "step"; text: string; title: string; ok: boolean }
  | { kind: "approval"; account: string; body: string; open: boolean };

const script = document.currentScript as HTMLScriptElement;
const key = script.dataset.key ?? "";
const server = new URL(script.src);
const wsUrl = `${server.protocol === "https:" ? "wss" : "ws"}://${server.host}/ws?key=${encodeURIComponent(key)}`;

let askFromPage: (q: string) => void = () => {};

function Widget() {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<Item[]>([]);
  const [text, setText] = useState("");
  const [useModel, setUseModel] = useState(true);
  const [busy, setBusy] = useState(false);
  const socket = useRef<WebSocket | null>(null);
  const log = useRef<HTMLDivElement>(null);

  const add = (item: Item) => setItems((x) => [...x, item]);
  const closeApprovals = () => setItems((x) => x.map((i) => (i.kind === "approval" ? { ...i, open: false } : i)));

  function receive(e: any) {
    if (e.type === "plan") {
      add({ kind: "meta", text: `Plan by ${e.by}: ${e.tools.join(" → ")}` });
      if (e.blocked.length) add({ kind: "warn", text: `Blocked ${e.blocked.join(", ")}: you did not ask to contact anyone.` });
    } else if (e.type === "tool") add({ kind: "step", title: e.name, ok: e.ok, text: `${e.summary} (${e.ms} ms)` });
    else if (e.type === "delta")
      setItems((x) => {
        const last = x.at(-1);
        return last?.kind === "answer" ? [...x.slice(0, -1), { kind: "answer", text: last.text + e.text }] : [...x, { kind: "answer", text: e.text }];
      });
    else if (e.type === "approval") add({ kind: "approval", account: e.account, body: e.body, open: true });
    else if (e.type === "done") {
      add({ kind: "meta", text: `Answer: ${e.source}` });
      if (e.note) add({ kind: "warn", text: e.note });
      setBusy(false);
    } else if (e.type === "decided") add({ kind: "meta", text: e.text });
    else if (e.type === "error") {
      add({ kind: "warn", text: e.text });
      setBusy(false);
    }
  }

  function connect(): Promise<WebSocket> {
    const current = socket.current;
    if (current?.readyState === WebSocket.OPEN) return Promise.resolve(current);
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(wsUrl);
      ws.onopen = () => resolve(ws);
      ws.onerror = () => reject(new Error("connection failed"));
      ws.onclose = () => { setBusy(false); closeApprovals(); };
      ws.onmessage = (m) => receive(JSON.parse(m.data));
      socket.current = ws;
    });
  }

  async function ask(question: string) {
    setOpen(true);
    if (busy || !question.trim()) return;
    setBusy(true);
    closeApprovals();
    add({ kind: "user", text: question });
    setText("");
    try {
      (await connect()).send(JSON.stringify({ type: "ask", message: question, useModel }));
    } catch {
      add({ kind: "warn", text: "Could not connect." });
      setBusy(false);
    }
  }
  askFromPage = ask;

  function decide(approve: boolean) {
    closeApprovals();
    socket.current?.send(JSON.stringify({ type: "decide", approve }));
  }

  useEffect(() => { log.current?.scrollTo(0, log.current.scrollHeight); }, [items]);

  if (!open) return <button className="launcher" onClick={() => setOpen(true)}>Ask the deal agent</button>;
  return (
    <div className="panel" role="dialog" aria-label="Deal agent">
      <header><span>Deal agent</span><button onClick={() => setOpen(false)}>Close</button></header>
      <div className="log" ref={log}>
        {!items.length && <div className="meta">Ask about an account, or pick a sample on the page.</div>}
        {items.map((i, n) =>
          i.kind === "step" ? (
            <div key={n} className={i.ok ? "step" : "step bad"}><b>{i.title}</b> {i.text}</div>
          ) : i.kind === "approval" ? (
            <div key={n} className="approval">
              <b>Needs your approval: email to {i.account}</b>
              <div>{i.body}</div>
              {i.open && <div><button className="go" onClick={() => decide(true)}>Approve and queue</button><button onClick={() => decide(false)}>Discard</button></div>}
            </div>
          ) : (
            <div key={n} className={i.kind}>{i.text}</div>
          ),
        )}
        {busy && <div className="meta">working…</div>}
      </div>
      <footer>
        <form onSubmit={(e: FormEvent) => { e.preventDefault(); void ask(text); }}>
          <input type="text" value={text} maxLength={300} onChange={(e) => setText(e.target.value)} placeholder="Ask about an account" aria-label="Question" />
          <button disabled={busy}>Send</button>
        </form>
        <label><input type="checkbox" checked={useModel} onChange={(e) => setUseModel(e.target.checked)} /> Use the language model (off = rules only)</label>
      </footer>
    </div>
  );
}

const host = document.createElement("div");
document.body.appendChild(host);
const shadow = host.attachShadow({ mode: "open" });
// A constructed stylesheet is not inline style, so the page needs no 'unsafe-inline'.
const sheet = new CSSStyleSheet();
sheet.replaceSync(CSS);
shadow.adoptedStyleSheets = [sheet];
createRoot(shadow.appendChild(document.createElement("div"))).render(<Widget />);
(window as any).DealAgent = { ask: (q: string) => askFromPage(q) };
