"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { definitions } from "@/lib/engine/terms";
import type { RedlineView, View } from "@/lib/view";
import { Bar } from "./Bar";
import { Checks, STATUS, type Choice } from "./Checks";
import { overlay, Paper } from "./Paper";

type Reply = { error?: string; view?: View } & Record<string, unknown>;
const WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"];
const count = (n: number) => WORDS[n] ?? String(n);

export const choices = (cs: { id: string; number: string; heading: string; text: string }[]): Choice[] =>
  cs.filter((c) => c.number).map((c) => ({ id: c.id, name: `${c.number}  ${(c.heading || c.text).slice(0, 60)}` }));

function headline(v: View): { title: string; lead: string } {
  const open = v.redlines.filter((r) => r.verdict);
  if (!open.length) return { title: `Every redline is dealt with. The contract is at version ${v.version}.`, lead: "Press Download Word file: it shows every change since version 1 as a tracked change." };
  const old = open.filter((r) => r.draftedOn < v.version);
  const has = (f: (x: NonNullable<RedlineView["verdict"]>) => boolean) => open.filter((r) => f(r.verdict!)).length;
  const parts = ([
    [has((x) => x.status === "ready" && x.moved.length > 0), "cites a clause that has moved", "cite a clause that has moved"],
    [has((x) => x.status === "conflict"), "changes words that were changed again since", "change words that were changed again since"],
    [has((x) => x.status === "confirm"), "needs a decision from you", "need a decision from you"],
    [has((x) => x.status === "blocked"), "would break the contract", "would break the contract"],
    [has((x) => x.status === "done"), "is already in the contract", "are already in the contract"],
  ] as const).filter(([n]) => n).map(([n, one, many]) => `${count(n).toLowerCase()} ${n === 1 ? one : many}`);
  const as = has((x) => x.status === "ready" && !x.moved.length);
  const base = Math.min(...open.map((r) => r.draftedOn));
  return {
    title: old.length ? `${count(old.length)} redline${old.length === 1 ? " was" : "s were"} drafted on ${old.every((r) => r.draftedOn === base) ? `version\u00a0${base}` : "earlier versions"}. The contract is now at version\u00a0${v.version}.`
      : `${count(open.length)} redline${open.length === 1 ? " is" : "s are"} waiting on version ${v.version}.`,
    lead: `${count(as)} can go in exactly as drafted${parts.length ? `, ${parts.join(", ").replace(/, ([^,]*)$/, " and $1")}` : ""}.`,
  };
}

export function Desk() {
  const [v, setView] = useState<View | null>(null);
  const [sel, setSel] = useState("");
  const [show, setShow] = useState<"redline" | "all" | "clean">("redline");
  const [busy, setBusy] = useState("");
  const [say, setSay] = useState<{ bad: boolean; text: string } | null>(null);
  const [edit, setEdit] = useState<{ id: string; version: number; text: string; as: "You" | "Colleague" } | null>(null);
  const [wish, setWish] = useState("");
  const untouched = v?.redlines.every((x) => x.state === "pending") && !say;
  const sheet = useRef<HTMLElement>(null);

  const call = useCallback(async (path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<Reply | null> => {
    setBusy(path || "load");
    setSay(null);
    try {
      const res = await fetch(`/api/desk${path}`, { method, headers: { "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
      const got: Reply = await res.json();
      const next = (got.view ?? (res.ok ? got : null)) as View | null;
      if (next?.clauses) setView(next);
      if (!res.ok) {
        setSay({ bad: true, text: got.error ?? "That did not work." });
        return null;
      }
      return got;
    } catch {
      setSay({ bad: true, text: "The desk did not answer. Reload the page to see whether your last step went in." });
      return null;
    } finally {
      setBusy("");
    }
  }, []);

  useEffect(() => {
    void call("");
  }, [call]);
  useEffect(() => {
    if (v && !v.redlines.some((r) => r.id === sel)) setSel((v.redlines.find((r) => r.verdict) ?? v.redlines[0])?.id ?? "");
  }, [v, sel]);
  // Another tab may have changed the matter while this one was in the background.
  useEffect(() => {
    const look = async () => {
      if (document.visibilityState !== "visible" || busy) return;
      const res = await fetch("/api/desk").catch(() => null);
      if (res?.ok) setView(await res.json());
    };
    document.addEventListener("visibilitychange", look);
    return () => document.removeEventListener("visibilitychange", look);
  }, [busy]);

  if (!v) {
    return (
      <>
        <Bar here="desk" />
        <main className="wait">{say ? <><p role="alert">{say.text}</p><button type="button" onClick={() => call("")}>Try again</button></> : <p>Opening the matter…</p>}</main>
      </>
    );
  }

  const r = v.redlines.find((x) => x.id === sel);
  const head = headline(v);
  const terms = [...definitions(v.clauses).keys()];
  const shown = show === "all" ? v.sinceFirst : overlay(v.clauses, show === "redline" ? r?.verdict?.preview ?? [] : []);
  const next = v.redlines.find((x) => x.verdict && x.id !== sel);
  const reveal = () => {
    if (window.matchMedia("(max-width: 1000px)").matches) sheet.current?.scrollIntoView({ block: "start" });
  };
  const choose = (id: string) => {
    setSel(id);
    setSay(null);
    setShow("redline");
    reveal();
  };
  const on = (path: string, body: object, x: RedlineView) => call(`/redlines/${x.id}/${path}`, { version: v.version, ...body });

  const saveEdit = async () => {
    if (!edit) return;
    const got = await call(`/clauses/${edit.id}`, { version: edit.version, text: edit.text, as: edit.as }, "PUT");
    if (!got) return;
    setEdit(null);
    if (got.saved) setSay({ bad: false, text: `Saved by ${edit.as === "You" ? "you" : "your colleague"}. The contract is at version ${(got.view as View).version}, and every waiting redline was checked again.` });
    else {
      setSel(String(got.redlineId));
      setShow("redline");
      reveal();
      setSay({ bad: true, text: "Not saved yet. The edit is waiting as a redline, with the reason beside it." });
    }
  };
  const ask = async () => {
    const got = await call("/redlines", { instruction: wish });
    if (!got) return;
    setSel(String(got.redlineId));
    setShow("redline");
    setWish("");
    reveal();
    const by = (got.view as View).redlines.find((x) => x.id === got.redlineId)?.draftedBy;
    setSay({ bad: false, text: `${by === "Rules" ? "Drafted by rules, not by a model." : `Drafted by a model (${by}).`} ${got.note}`.trim() });
  };

  return (
    <>
      <Bar here="desk">
        <button type="button" disabled={Boolean(busy)} onClick={async () => { if (await call("/reset", {})) setSay({ bad: false, text: "The sample is back to how it started." }); setEdit(null); }}>Reset sample data</button>
      </Bar>
      <main>
        <section className="top">
          <div>
            <p className="who">For legal teams who edit one contract together. Each drafted change is checked against the contract as it is now, before it lands.</p>
            <h1>{head.title}</h1>
            <p>{head.lead}</p>
            {untouched && r?.verdict && (
              <>
                <p className="start wide">Start on the right: read what the checks found, then press <b>{r.verdict.status === "ready" ? `Land as version ${v.version + 1}` : "a way out of it"}</b>.</p>
                <button type="button" className="main start narrow" onClick={() => choose(r.id)}>Start: {r.title}</button>
              </>
            )}
          </div>
          <div className="since-list">
            <h2>{v.version > 4 ? "Latest versions" : "What happened in between"}</h2>
            <ol>
              {v.versions.slice(1).slice(-4).map((x) => <li key={x.number}><b>v{x.number}</b> {x.author}: {x.note}</li>)}
            </ol>
          </div>
        </section>

        <p className={`say ${say ? (say.bad ? "bad" : "good") : "none"}`} role="status">{busy === "/redlines" ? (v.modelConnected ? "Drafting. A model can take up to 25 seconds." : "Drafting…") : say?.text}</p>

        <div className="desk">
          <section className="queue" aria-label="Redlines">
            <h2>Redlines</h2>
            <ul>
              {v.redlines.map((x) => (
                <li key={x.id}>
                  <button type="button" aria-pressed={x.id === sel} onClick={() => choose(x.id)}>
                    <span>{x.title}</span>
                    <small className={x.verdict?.status ?? x.state}>
                      {x.verdict ? (x.verdict.status === "ready" && x.verdict.moved.length ? "Can land, reference corrected" : STATUS[x.verdict.status])
                        : x.state === "landed" ? `Landed in version ${x.landedVersion}` : "Dismissed"}
                    </small>
                  </button>
                </li>
              ))}
            </ul>
            <form onSubmit={(e) => { e.preventDefault(); void ask(); }}>
              <label>Ask for a redline
                <textarea rows={3} value={wish} maxLength={1000} onChange={(e) => setWish(e.target.value)} placeholder="Change 45 days to 60 days in clause 4.2" />
              </label>
              <button type="submit" disabled={Boolean(busy) || wish.trim().length < 4}>Draft redline</button>
              <p className="hint">{v.modelConnected ? "A model drafts it, and the same checks run on its draft. If it does not answer, rules draft plain instructions and the page says so." : "No model is connected, so rules draft plain instructions like the one above."}</p>
            </form>
          </section>

          <section className="sheet" ref={sheet} aria-label="Checks">
            {r && (
              <>
                <h2>{r.title}</h2>
                <p className="ask">“{r.instruction}”</p>
                <p className="hint">Drafted by {r.draftedBy === "You" ? "you" : r.draftedBy} on version {r.draftedOn}</p>
                {r.verdict ? (
                  <>
                    <p className={`status ${r.verdict.status}`}>{STATUS[r.verdict.status]}</p>
                    <Checks
                      key={`${r.id}-${r.verdict.findings.map((f) => f.key).join()}`} verdict={r.verdict} clauses={choices(v.clauses)} terms={terms} busy={Boolean(busy)}
                      landLabel={`Land as version ${v.version + 1}`}
                      act={{
                        land: async (confirmed) => { if (await on("land", { confirmed }, r)) setSay({ bad: false, text: `Landed as version ${v.version + 1}. The other redlines were checked against it.` }); },
                        fix: (f, target) => void on("revise", { by: { how: "fix", key: f.key, target } }, r),
                        words: (clauseId, text) => void on("revise", { by: { how: "words", clauseId, text } }, r),
                        dismiss: () => void call(`/redlines/${r.id}/dismiss`, { dismissed: true }),
                      }}
                    />
                  </>
                ) : (
                  <>
                    <p className={`status ${r.state}`}>{r.state === "landed" ? `Landed in version ${r.landedVersion}` : "Dismissed"}</p>
                    <div className="row end">
                      {next && <button type="button" className="main" onClick={() => choose(next.id)}>Next: {next.title}</button>}
                      {r.state === "dismissed" && <button type="button" disabled={Boolean(busy)} onClick={() => call(`/redlines/${r.id}/dismiss`, { dismissed: false })}>Put back</button>}
                    </div>
                  </>
                )}
              </>
            )}
          </section>

          <section className="doc" aria-label="Contract">
            <div className="tools">
              <div className="seg" role="group" aria-label="Show">
                {([["redline", "This redline"], ["all", "Since version 1"], ["clean", "Clean"]] as const).map(([k, t]) => (
                  <button type="button" key={k} aria-pressed={show === k} onClick={() => setShow(k)}>{t}</button>
                ))}
              </div>
              <button type="button" disabled={Boolean(busy) || !v.canUndo} onClick={() => call("/undo", { version: v.version })}>Undo last change</button>
              <a className="button" href="/api/desk/word">Download Word file</a>
            </div>
            <Paper
              title={`${v.title}, version ${v.version}`} paras={shown} focus={`${sel}-${show}`}
              onEdit={(id) => { setShow("clean"); setEdit({ id, version: v.version, text: v.clauses.find((c) => c.id === id)!.text, as: "You" }); }}
              editing={show === "clean" ? edit?.id : null}
              editor={edit && (
                <form className="words" onSubmit={(e) => { e.preventDefault(); void saveEdit(); }}>
                  <textarea aria-label="Clause text" rows={5} maxLength={20000} value={edit.text} onChange={(e) => setEdit({ ...edit, text: e.target.value })} />
                  <div className="row">
                    <label>Save as
                      <select value={edit.as} onChange={(e) => setEdit({ ...edit, as: e.target.value as "You" })}><option>You</option><option>Colleague</option></select>
                    </label>
                    <button type="submit" disabled={Boolean(busy)}>Save edit</button>
                    <button type="button" className="quiet" onClick={() => setEdit(null)}>Cancel</button>
                  </div>
                </form>
              )}
            />
          </section>
        </div>

        {v.events.length > 0 && (
          <section className="log">
            <h2>Log</h2>
            <ol>{v.events.map((e) => <li key={e.id}><b>{e.actor}</b> {e.text}</li>)}</ol>
          </section>
        )}
        <footer>The contract and the parties are invented. The eight sample redlines were written by hand, with mistakes a model could make. This is a tool for checking edits, not legal advice.</footer>
      </main>
    </>
  );
}
