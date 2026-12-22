"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { Scan, Verdict } from "../lib/door";
import { readPass } from "../lib/pass";
import type { Mode, Rush, Sale } from "../lib/sales";

const DOORS = ["Front door", "Side door"] as const;
type Door = (typeof DOORS)[number];
type Note = { id: number; tone: "good" | "bad" | "warn"; text: string };
type Held = { passId: string; token: string };

async function post<T>(path: string, payload: unknown): Promise<T> {
  const res = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(payload) });
  if (!res.ok) throw new Error(`${path} ${res.status}`);
  return res.json();
}

function describe(v: Verdict): Omit<Note, "id"> {
  const who = `${v.door}: pass ${v.passId}`;
  if (v.result === "admitted") return { tone: "good", text: `${who} confirmed by the server.` };
  if (v.result === "already_here") return { tone: "bad", text: `${who} was already used at this door.` };
  if (v.result === "two_doors") return { tone: "bad", text: `${who} was used at two doors (also ${v.other}). Flag for the door staff.` };
  return { tone: "bad", text: `${v.door}: not a real pass for tonight.` };
}

export default function Page() {
  const night = useRef("");
  const publicKey = useRef<JsonWebKey | null>(null);
  const pendingKey = useRef<string | null>(null);
  const seen = useRef(new Set<string>());
  const noteId = useRef(0);

  const [ready, setReady] = useState(false);
  const [rushes, setRushes] = useState<Rush[]>([]);
  const [busy, setBusy] = useState<Mode | null>(null);
  const [phoneOnline, setPhoneOnline] = useState(true);
  const [taps, setTaps] = useState(0);
  const [wallet, setWallet] = useState<Held[]>([]);
  const [doorOnline, setDoorOnline] = useState<Record<Door, boolean>>({ "Front door": true, "Side door": true });
  const [queued, setQueued] = useState<Scan[]>([]);
  const [phoneNotes, setPhoneNotes] = useState<Note[]>([]);
  const [doorNotes, setDoorNotes] = useState<Note[]>([]);

  const note = (set: typeof setDoorNotes, n: Omit<Note, "id">) =>
    set((all) => [{ ...n, id: ++noteId.current }, ...all].slice(0, 6));

  const start = useCallback(async () => {
    night.current = `web-${Math.random().toString(36).slice(2, 12).padEnd(10, "0")}`;
    const state = await post<{ publicKey: JsonWebKey }>("/api/night", { night: night.current });
    publicKey.current = state.publicKey;
    pendingKey.current = null;
    seen.current.clear();
    setWallet([]); setQueued([]); setTaps(0); setPhoneNotes([]); setDoorNotes([]); setRushes([]);
    setPhoneOnline(true);
    setDoorOnline({ "Front door": true, "Side door": true });
    setReady(true);
  }, []);

  useEffect(() => { void start(); }, [start]);

  async function runRush(mode: Mode) {
    setBusy(mode);
    try {
      const result = await post<Rush>("/api/rush", { mode });
      setRushes((all) => [...all.filter((r) => r.mode !== mode), result].sort((a) => (a.mode === "safe" ? -1 : 1)));
    } finally {
      setBusy(null);
    }
  }

  async function send(key: string) {
    const sale = await post<Sale>("/api/buy", { night: night.current, key });
    pendingKey.current = null;
    setTaps(0);
    if (sale.status === "sold_out") return note(setPhoneNotes, { tone: "bad", text: "Sold out. You were not charged." });
    setWallet((w) => (w.some((p) => p.passId === sale.passId) ? w : [...w, { passId: sale.passId, token: sale.token }]));
    const text = sale.status === "repeat"
      ? `Same purchase sent again. Same pass ${sale.passId}, no second charge.`
      : `Charged once. Pass ${sale.passId} is saved on the phone.`;
    note(setPhoneNotes, { tone: "good", text });
  }

  async function tapBuy() {
    // Taps made while a purchase is unanswered reuse its key, so they cannot become a second charge.
    pendingKey.current ??= crypto.randomUUID();
    if (phoneOnline) return send(pendingKey.current);
    setTaps((t) => t + 1);
    note(setPhoneNotes, { tone: "warn", text: "No signal. The purchase is waiting on the phone." });
  }

  async function togglePhone(online: boolean) {
    setPhoneOnline(online);
    if (online && pendingKey.current) {
      const key = pendingKey.current;
      for (let i = 0; i < taps; i++) await send(key);
    }
  }

  async function show(pass: Held, door: Door) {
    const online = doorOnline[door];
    const scan: Scan = { token: pass.token, door, scannedAt: new Date().toISOString(), offline: !online };
    if (online) {
      const [verdict] = await post<Verdict[]>("/api/door", { night: night.current, scans: [scan] });
      seen.current.add(`${door}:${pass.passId}`);
      return note(setDoorNotes, describe(verdict));
    }
    const read = publicKey.current && (await readPass(pass.token, publicKey.current));
    if (!read) return note(setDoorNotes, { tone: "bad", text: `${door}: not a real pass for tonight.` });
    if (seen.current.has(`${door}:${read.id}`)) {
      return note(setDoorNotes, { tone: "bad", text: `${door}: pass ${read.id} was already used at this door.` });
    }
    seen.current.add(`${door}:${read.id}`);
    setQueued((q) => [...q, scan]);
    note(setDoorNotes, { tone: "warn", text: `${door}: pass ${read.id} admitted with no signal. Signature checked on the scanner.` });
  }

  async function toggleDoor(door: Door, online: boolean) {
    setDoorOnline((d) => ({ ...d, [door]: online }));
    const mine = queued.filter((s) => s.door === door);
    if (!online || !mine.length) return;
    const verdicts = await post<Verdict[]>("/api/door", { night: night.current, scans: mine });
    setQueued((q) => q.filter((s) => s.door !== door));
    verdicts.forEach((v) => note(setDoorNotes, describe(v)));
  }

  return (
    <main>
      <h1>Saturday, 11 pm: everyone buys a skip-the-line pass at once</h1>
      <p className="muted">
        Door rush passes for a college-town bar. Sell into a burst without overselling or double charging, and keep the line
        moving when phones and door scanners lose signal. All guests and sales are invented.
      </p>
      <div className="row"><button onClick={() => void start()}>Start a new night</button></div>

      <section className="card">
        <h2>1. The rush</h2>
        <p>400 guests tap Buy in the same instant for the last 120 passes. One in four phones retries before it gets an answer.</p>
        <div className="row">
          <button className="primary" disabled={!ready || !!busy} onClick={() => void runRush("safe")}>
            {busy === "safe" ? "Running…" : "Run the rush: safe checkout"}
          </button>
          <button disabled={!ready || !!busy} onClick={() => void runRush("naive")}>
            {busy === "naive" ? "Running…" : "Run the rush: naive checkout"}
          </button>
        </div>
        {rushes.length > 0 && (
          <div className="scroll">
            <table>
              <thead>
                <tr><th>Checkout</th><th>Passes issued (limit 120)</th><th>Oversold</th><th>Charged twice</th><th>Retries given the same pass</th><th>Told sold out</th><th>Median answer</th><th>95th percentile</th></tr>
              </thead>
              <tbody>
                {rushes.map((r) => (
                  <tr key={r.mode}>
                    <td>{r.mode === "safe" ? "Safe" : "Naive"}</td>
                    <td>{r.passes}</td>
                    <td className={r.oversold ? "bad" : "good"}>{r.oversold}</td>
                    <td className={r.chargedTwice ? "bad" : "good"}>{r.chargedTwice}</td>
                    <td>{r.repeats}</td>
                    <td>{r.soldOut}</td>
                    <td>{r.p50} ms</td>
                    <td>{r.p95} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="grid">
        <section className="card">
          <h2>2. A guest&apos;s phone</h2>
          <label><input type="checkbox" checked={phoneOnline} onChange={(e) => void togglePhone(e.target.checked)} /> Phone has signal</label>
          <div className="row">
            <button className="primary" disabled={!ready} onClick={() => void tapBuy()}>Buy skip-the-line pass</button>
            {taps > 0 && <span className="warn">Waiting for signal: {taps} {taps === 1 ? "tap" : "taps"}, 1 purchase</span>}
          </div>
          {wallet.map((p) => (
            <div className="pass" key={p.passId}>
              <strong>Skip the line · {p.passId}</strong>
              <div className="row">
                {DOORS.map((d) => (
                  <button key={d} onClick={() => void show(p, d)}>Show at {d.toLowerCase()}</button>
                ))}
              </div>
            </div>
          ))}
          <ul className="log">{phoneNotes.map((n) => <li key={n.id} className={n.tone}>{n.text}</li>)}</ul>
        </section>

        <section className="card">
          <h2>3. The door scanners</h2>
          <div className="row">
            {DOORS.map((d) => (
              <label key={d}>
                <input type="checkbox" checked={doorOnline[d]} onChange={(e) => void toggleDoor(d, e.target.checked)} /> {d} has signal
              </label>
            ))}
          </div>
          <p className="muted">Scans waiting to sync: {queued.length}</p>
          {doorNotes.length === 0 && <p className="muted">Buy a pass, then show it at a door.</p>}
          <ul className="log">{doorNotes.map((n) => <li key={n.id} className={n.tone}>{n.text}</li>)}</ul>
        </section>
      </div>
    </main>
  );
}
