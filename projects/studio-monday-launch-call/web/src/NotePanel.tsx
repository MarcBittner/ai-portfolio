import { useEffect, useMemo, useRef, useState } from "react";
import { Copy } from "./Copy.tsx";
import { factsFor, hasNews } from "./facts.ts";
import type { Facts } from "./facts.ts";
import type { Outcome } from "./plan.ts";
import type { Expected, Plan, Studio } from "./types.ts";

interface Check { rule: string; says: string; ok: boolean; fault: string }
interface Note { text: string; by: "model" | "rules"; why: string; checks: Check[] }

async function post<T>(path: string, body: unknown, signal: AbortSignal): Promise<T> {
  const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal });
  if (r.ok) return (await r.json()) as T;
  const said = (await r.json().catch(() => null)) as { detail?: unknown } | null;
  throw new Error(typeof said?.detail === "string" ? said.detail : "The server could not do that.");
}

function Writer({ facts }: { facts: Facts }) {
  const [note, setNote] = useState<Note | null>(null);
  const [checked, setChecked] = useState("");
  const [fault, setFault] = useState("");
  const [busy, setBusy] = useState("");
  const running = useRef<AbortController | null>(null);
  useEffect(() => () => running.current?.abort(), []);

  const run = async (what: string, work: (signal: AbortSignal) => Promise<void>) => {
    if (busy) return;
    const stop = new AbortController();
    running.current = stop;
    setBusy(what);
    setFault("");
    try {
      await work(AbortSignal.any([stop.signal, AbortSignal.timeout(40_000)]));
    } catch (e) {
      if (stop.signal.aborted) return;
      setFault(e instanceof TypeError || (e as Error).name === "TimeoutError" ? "The server did not answer. Try again in a moment." : (e as Error).message);
    }
    if (!stop.signal.aborted) setBusy("");
  };
  const write = () => run("write", async (signal) => {
    const n = await post<Note>("/api/note", facts, signal);
    setNote(n);
    setChecked(n.text);
  });
  const check = () => run("check", async (signal) => {
    const text = note!.text;
    const { checks } = await post<{ checks: Check[] }>("/api/check", { facts, text }, signal);
    setNote((n) => n && { ...n, checks });
    setChecked(text);
  });
  const edited = !!note && note.text !== checked;

  return (
    <>
      <button className={note ? "" : "main"} disabled={!!busy} onClick={write}>{busy === "write" ? "Writing..." : note ? "Write it again" : "Write the note"}</button>
      {fault && <p className="late" role="alert">{fault}</p>}
      {note && (
        <div className="two note">
          <div>
            <p className="by"><b>{note.by === "model" ? "Written by a language model" : "Written by fixed rules"}.</b> {note.why}</p>
            <textarea aria-label="Note to the client" rows={16} maxLength={6000} value={note.text}
              onChange={(e) => setNote({ ...note, text: e.target.value })} />
            <div className="actions">
              <button disabled={!!busy || !edited} onClick={check}>{busy === "check" ? "Checking..." : "Check my edits"}</button>
              <Copy text={note.text} label="Copy the note" />
            </div>
          </div>
          <div>
            <h3>{edited ? "Checks, before your edits" : "Checks"}</h3>
            <ul className={edited ? "checks stale" : "checks"}>
              {note.checks.map((c) => (
                <li key={c.rule} className={c.ok ? "" : "bad"}><b>{c.ok ? "Pass" : "Stop"}</b> <span>{c.says}{!c.ok && <>: {c.fault}</>}</span></li>
              ))}
            </ul>
            <p className="fine">The checks look for words, dates and numbers. They cannot tell whether the tone is right: read it before you send it. Nothing is sent from here.</p>
          </div>
        </div>
      )}
    </>
  );
}

export function NotePanel({ s, plan, o, expected }: { s: Studio; plan: Plan; o: Outcome; expected: Expected }) {
  const all = useMemo(() => s.jobs.filter((j) => j.signed).map((j) => factsFor(s, plan, o, j, expected)), [s, plan, o, expected]);
  const news = all.filter(hasNews);
  const [chosen, setChosen] = useState("");
  const facts = all.find((f) => f.client === chosen) ?? news[0] ?? all[0];
  return (
    <section>
      <h2>{news.length ? `${news.length} ${news.length === 1 ? "client needs" : "clients need"} to hear from you` : "No client needs to hear bad news"}</h2>
      <p>The test results, in words a marketing lead can act on. The page sends the facts of this one launch and the other clients' names to its server; a model never gets the names.</p>
      <div className="actions">
        <label>Client{" "}
          <select value={facts.client} onChange={(e) => setChosen(e.target.value)}>
            {all.map((f) => <option key={f.client} value={f.client}>{f.client}{hasNews(f) ? "" : " (nothing new)"}</option>)}
          </select>
        </label>
      </div>
      <Writer key={JSON.stringify(facts)} facts={facts} />
    </section>
  );
}
