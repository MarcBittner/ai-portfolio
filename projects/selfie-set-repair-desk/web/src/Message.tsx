import { useEffect, useRef, useState } from "react";
import type { Brief, Verdict } from "./rules";

const LANGS = { en: "English", es: "Spanish", de: "German" };
type Answer = { text: string; source: "model" | "rules"; note: string };

export default function Message({ v, b, lang }: { v: Verdict; b: Brief; lang: string }) {
  const [to, setTo] = useState(lang in LANGS ? lang : "en");
  const [got, setGot] = useState<Answer | null>(null);
  const [state, setState] = useState<"" | "busy" | "failed" | "copied" | "by hand">("");
  const turn = useRef(0);
  const facts = JSON.stringify({
    lang: to, state: v.state, photos: v.kept.length, asks: v.asks.slice(0, 60), first: v.window.from, last: v.window.to, gap_months: b.gapMonths,
    open_from: v.openFrom ?? null,
  });
  useEffect(() => { turn.current++; setGot(null); setState(""); }, [facts]);
  const write = async () => {
    const mine = ++turn.current;
    setState("busy");
    try {
      const r = await fetch("/api/message", { method: "POST", headers: { "content-type": "application/json" }, body: facts, signal: AbortSignal.timeout(30000) });
      if (!r.ok) throw new Error(String(r.status));
      const a = (await r.json()) as Answer;
      if (mine === turn.current) { setGot(a); setState(""); }
    } catch {
      if (mine === turn.current) setState("failed");
    }
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(got!.text); setState("copied"); } catch { setState("by hand"); }
  };
  return (
    <section className="message" aria-label="Message to the contributor">
      <h3>Message to the contributor</h3>
      <div className="bar">
        <label>Language <select value={to} onChange={(e) => setTo(e.target.value)}>{Object.entries(LANGS).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></label>
        <button type="button" onClick={write} disabled={state === "busy"}>{state === "busy" ? "Writing…" : "Write the message"}</button>
        {got && <button type="button" onClick={copy}>{state === "copied" ? "Copied" : "Copy"}</button>}
      </div>
      {state === "failed" && <p className="bad" role="alert">The message could not be written. Your work is safe. Press "Write the message" again.</p>}
      {state === "by hand" && <p className="note">This browser does not let a page copy. Mark the text and copy it.</p>}
      {got && <><p className={got.source === "model" ? "source model" : "source"}>{got.note}</p><pre lang={to}>{got.text}</pre></>}
    </section>
  );
}
