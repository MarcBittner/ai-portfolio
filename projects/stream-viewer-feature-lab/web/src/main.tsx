import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { BROWSER_CHECK_IDS, CheckResult, runBrowserCheck } from "./acceptance";
import { ChatMsg, describeError, formatViewers, lastId, mergeMessages } from "./chatState";
import { LADDER, PlayerState, Profile, bandwidthAt, initialState, stepPlayer } from "./player";

const NETWORKS: { id: Profile; label: string }[] = [
  { id: "good", label: "Good (about 6 Mbps)" },
  { id: "congested", label: "Congested (about 0.9 Mbps)" },
  { id: "flaky", label: "Flaky (drops every 10 s)" },
  { id: "offline", label: "Offline" },
];

function sessionId(): string {
  let sid = sessionStorage.getItem("sid");
  if (!sid) {
    sid = Math.random().toString(36).slice(2, 12);
    sessionStorage.setItem("sid", sid);
  }
  return sid;
}

function Stage({ rung, stalled, playing, viewers }: { rung: number; stalled: boolean; playing: boolean; viewers: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const live = useRef({ rung, playing: playing && !stalled });
  live.current = { rung, playing: playing && !stalled };
  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    let frame = 0;
    let t = 0;
    const draw = () => {
      const k = Math.round((LADDER[live.current.rung]?.height ?? 240) / 36);
      if (canvas.width !== 16 * k) {
        canvas.width = 16 * k;
        canvas.height = 9 * k;
      }
      if (live.current.playing) t += 0.02;
      const { width: w, height: h } = canvas;
      const g = ctx.createLinearGradient(0, 0, w, h);
      g.addColorStop(0, `hsl(${(t * 40) % 360},60%,22%)`);
      g.addColorStop(1, `hsl(${(t * 40 + 120) % 360},60%,12%)`);
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 6; i++) {
        ctx.fillStyle = `hsla(${(i * 60 + t * 80) % 360},80%,60%,0.55)`;
        ctx.beginPath();
        ctx.arc(w * (0.5 + 0.38 * Math.sin(t * (1 + i * 0.3) + i)), h * (0.5 + 0.3 * Math.cos(t * (0.8 + i * 0.2) + i * 2)), h * 0.09, 0, Math.PI * 2);
        ctx.fill();
      }
      frame = requestAnimationFrame(draw);
    };
    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, []);
  return (
    <div className="stage" data-t="stage">
      <canvas ref={ref} aria-label="Simulated live stream" />
      <span className="badge live">LIVE</span>
      <span className="badge viewers" data-t="viewers">{formatViewers(viewers)} watching</span>
      <span className="badge quality" data-t="quality">{LADDER[rung]?.label}</span>
      {stalled && <div className="buffering" role="status" data-t="buffering">Buffering…</div>}
      {!playing && !stalled && <div className="buffering" data-t="paused">Paused</div>}
    </div>
  );
}

function Chat({ offline, onViewers }: { offline: boolean; onViewers: (n: number) => void }) {
  const [msgs, setMsgs] = useState<ChatMsg[]>([]);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const last = useRef(0);
  const box = useRef<HTMLDivElement>(null);
  last.current = lastId(msgs);

  useEffect(() => {
    if (offline) return;
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const r = await fetch(`api/chat?after=${last.current}`);
        if (r.ok && !stop) {
          const d = await r.json();
          setMsgs((cur) => mergeMessages(cur, d.messages));
          onViewers(d.viewers);
        }
      } catch {
        // the next tick retries
      }
      if (!stop) timer = setTimeout(poll, 1000);
    };
    poll();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [offline, onViewers]);

  useEffect(() => {
    box.current?.scrollTo({ top: box.current.scrollHeight });
  }, [msgs.length]);

  const send = useCallback(async () => {
    if (sending) return;
    setSending(true);
    try {
      const r = await fetch("api/chat", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ sid: sessionId(), text }) });
      const body = await r.json().catch(() => null);
      if (r.ok) {
        setMsgs((cur) => mergeMessages(cur, [body]));
        setText("");
        setError("");
      } else {
        setError(describeError(r.status, body));
      }
    } catch {
      setError(describeError(503, null));
    } finally {
      setSending(false);
    }
  }, [text, sending]);

  return (
    <section className="chat" data-t="chat" aria-label="Live chat">
      <h2>Live chat</h2>
      {offline && <div className="conn" role="status" data-t="reconnecting">Connection lost. Reconnecting, new messages will catch up.</div>}
      <div className="msgs" ref={box} aria-live="polite">
        {msgs.map((m) => (
          <div key={m.id} className={`msg ${m.kind}`}>
            <b>{m.user}</b> {m.text}
          </div>
        ))}
      </div>
      <div className="err" role="alert" data-t="chat-error">{error}</div>
      <form className="send" onSubmit={(e) => { e.preventDefault(); send(); }}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Say something" aria-label="Chat message" id="chat-input" disabled={offline} />
        <button type="submit" id="chat-send" disabled={offline || sending}>Send</button>
      </form>
    </section>
  );
}

function Viewer() {
  const [net, setNet] = useState<Profile>("good");
  const [p, setP] = useState<PlayerState>(initialState());
  const [viewers, setViewers] = useState(0);
  const netRef = useRef(net);
  netRef.current = net;

  useEffect(() => {
    const id = setInterval(() => setP((s) => stepPlayer(s, bandwidthAt(netRef.current, s.tick))), 1000);
    return () => clearInterval(id);
  }, []);

  const toggle = () => setP((s) => ({ ...s, playing: !s.playing }));
  const quality = p.auto ? "auto" : String(p.manual);

  return (
    <main>
      <div>
        <Stage rung={p.rung} stalled={p.stalled} playing={p.playing} viewers={viewers} />
        <div className="controls">
          <button id="play" onClick={toggle} aria-label={p.playing ? "Pause" : "Play"}>{p.playing ? "Pause" : "Play"}</button>
          <label>
            Quality{" "}
            <select id="quality" value={quality} onChange={(e) => setP((s) => (e.target.value === "auto" ? { ...s, auto: true } : { ...s, auto: false, manual: Number(e.target.value) }))}>
              <option value="auto">Auto</option>
              {LADDER.map((r, i) => <option key={r.label} value={i}>{r.label}</option>)}
            </select>
          </label>
          <label>
            Simulated network{" "}
            <select id="network" value={net} onChange={(e) => setNet(e.target.value as Profile)}>
              {NETWORKS.map((n) => <option key={n.id} value={n.id}>{n.label}</option>)}
            </select>
          </label>
        </div>
        <div className="stats" data-t="stats">
          <div className="stat"><b>{LADDER[p.rung]?.label}</b><span>playing now ({LADDER[p.rung]?.kbps} kbps)</span></div>
          <div className="stat"><b>{p.buffer.toFixed(1)} s</b><span>buffered</span></div>
          <div className="stat"><b>{bandwidthAt(net, Math.max(0, p.tick - 1))} kbps</b><span>connection</span></div>
          <div className="stat"><b data-t="stalls">{p.stalls}</b><span>stalls</span></div>
        </div>
        <p className="sub">Try it: set the network to Congested and watch quality step down before the buffer empties, then set it to Offline to see buffering and chat reconnecting. The stream and chat are synthetic.</p>
      </div>
      <Chat offline={net === "offline"} onViewers={setViewers} />
    </main>
  );
}

interface Criterion { id: string; title: string; owner: string; where: "browser" | "server" }
interface Ticket { id: string; title: string; problem: string; states: string[]; criteria: Criterion[]; notes: { role: string; text: string }[] }

function TicketView() {
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [results, setResults] = useState<Record<string, CheckResult>>({});

  useEffect(() => {
    fetch("api/ticket").then((r) => r.json()).then(setTicket).catch(() => setTicket(null));
  }, []);

  const runOne = useCallback(async (c: Criterion) => {
    let res: CheckResult;
    if (c.where === "browser") {
      res = runBrowserCheck(c.id);
    } else {
      try {
        res = await (await fetch(`api/acceptance/${c.id}`, { method: "POST" })).json();
      } catch {
        res = { id: c.id, pass: false, detail: "the check could not reach the server" };
      }
    }
    setResults((cur) => ({ ...cur, [c.id]: res }));
  }, []);

  if (!ticket) return <div className="panel muted">Loading ticket…</div>;
  const done = ticket.criteria.filter((c) => results[c.id]);
  const passed = done.filter((c) => results[c.id]?.pass).length;
  return (
    <div className="panel" data-t="ticket">
      <div className="card">
        <h2>{ticket.id}: {ticket.title}</h2>
        <p>{ticket.problem}</p>
        <p className="muted">States designed for: {ticket.states.join(" · ")}</p>
      </div>
      <div className="card">
        <h2>Acceptance criteria <span className="muted">({BROWSER_CHECK_IDS.length} run in your browser, the rest on the server)</span></h2>
        <p><button id="run-all" onClick={() => ticket.criteria.forEach(runOne)}>Run all checks</button> <span data-t="summary">{done.length ? `${passed} of ${ticket.criteria.length} passing` : "not run yet"}</span></p>
        <table>
          <tbody>
            {ticket.criteria.map((c) => {
              const r = results[c.id];
              return (
                <tr key={c.id} data-id={c.id}>
                  <td><button onClick={() => runOne(c)} aria-label={`Run ${c.id}`}>Run</button></td>
                  <td>{c.title}<div className="muted">{c.id} · asked by {c.owner} · runs {c.where === "browser" ? "in the browser" : "on the server"}</div>{r && <div className="muted">{r.detail}</div>}</td>
                  <td className={r ? (r.pass ? "pass" : "fail") : "muted"} data-t="result">{r ? (r.pass ? "pass" : "FAIL") : "-"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="card">
        <h2>Review notes</h2>
        {ticket.notes.map((n) => <p key={n.role}><span className="role">{n.role}</span>{n.text}</p>)}
      </div>
    </div>
  );
}

function App() {
  const [tab, setTab] = useState<"viewer" | "ticket">("viewer");
  return (
    <>
      <header>
        <div>
          <h1>Stream viewer feature lab</h1>
          <div className="sub">A watch page with adaptive playback and live chat, built in React and TypeScript on a Python chat service, with the acceptance checks that product, design and QA signed off beside it. Everything on screen is synthetic.</div>
        </div>
        <nav>
          <button aria-pressed={tab === "viewer"} onClick={() => setTab("viewer")} id="tab-viewer">Watch page</button>
          <button aria-pressed={tab === "ticket"} onClick={() => setTab("ticket")} id="tab-ticket">Ticket and checks</button>
        </nav>
      </header>
      {tab === "viewer" ? <Viewer /> : <TicketView />}
    </>
  );
}

createRoot(document.getElementById("root") as HTMLElement).render(<App />);
