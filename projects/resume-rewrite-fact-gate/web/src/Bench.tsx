import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import type { Draft } from "./App";
import { Marked, Why } from "./Marked";
import type { Checked, Suite, Tailored } from "./types";

export function Bench({ draft, setDraft, suite, watch }: { draft: Draft; setDraft: (d: Draft) => void; suite: Suite; watch: string[] }) {
  const [got, setGot] = useState<Checked>();
  const [error, setError] = useState("");
  const [rewrite, setRewrite] = useState<Tailored>();
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);
  const edit = (part: Partial<Draft>) => { setDraft({ ...draft, ...part }); setRewrite(undefined); };

  useEffect(() => {
    const n = ++latest.current;
    const timer = setTimeout(() => {
      call<Checked>("check", { ...draft, watch }).then((r) => { if (n === latest.current) { setGot(r); setError(""); } })
        .catch((e) => { if (n === latest.current) { setGot(undefined); setError(e.message); } });
    }, 250);
    return () => clearTimeout(timer);
  }, [draft, watch]);

  const ask = async () => {
    setBusy(true); setError("");
    const n = latest.current;
    try {
      const r = await call<Tailored>("tailor", { ...draft, line: draft.line ?? got?.result?.line ?? 0, watch });
      if (n === latest.current) { setDraft({ ...draft, text: r.text, line: r.line }); setRewrite(r); }
    } catch (e) { setError((e as Error).message); }
    setBusy(false);
  };
  const r = got?.result;

  return <>
    <h1>Is this rewritten line true to the resume?</h1>
    <p>Paste any resume, job and rewrite. The server writes none of it to disk.</p>
    <section className="two">
      <div>
        <label className="stack">Resume<textarea rows={11} maxLength={12000} value={draft.resume} onChange={(e) => edit({ resume: e.target.value, line: null })} /></label>
        <p className="hint">Start each job with title, employer and dates on one row: <code>Cook | A Cafe | 2020 to 2022</code></p>
        <label className="stack">Job<textarea rows={4} maxLength={12000} value={draft.job} onChange={(e) => edit({ job: e.target.value })} /></label>
      </div>
      <div>
        <label className="stack">Resume line being rewritten
          <select value={draft.line ?? ""} onChange={(e) => edit({ line: e.target.value === "" ? null : Number(e.target.value) })}>
            <option value="">Find the closest line</option>
            {got?.lines.map((l, i) => <option key={i} value={i}>{l.text}</option>)}</select></label>
        <label className="stack">Rewritten line<textarea rows={3} maxLength={600} value={draft.text} onChange={(e) => edit({ text: e.target.value })} /></label>
        <button className="primary" disabled={busy || !got} onClick={ask}>{busy ? "Writing…" : "Rewrite it for this job"}</button>
        {!suite.model && <p className="hint">No model is connected here, so plain rules write the line.</p>}
        {error && <p className="error" role="alert">{error}</p>}
        {rewrite && <div className="reading"><p><b>Written by: {rewrite.source}.</b> {rewrite.note}</p>
          {rewrite.attempts.map((a, i) => <div key={i}><p>Answer {i + 1}: <Marked text={a.text} findings={a.findings} /></p><Why findings={a.findings} /></div>)}</div>}
        {r && <div className={`answer ${r.state}`} aria-live="polite">
          <p className="lead">{r.state === "invented" ? "It claims something the resume does not say." : r.state === "unread" ? "A person should read this one." : "The rules find nothing invented."}</p>
          <p className="big"><Marked text={draft.text} findings={r.findings} /></p>
          <Why findings={r.findings} />
          <p className="hint">Compared with: {got.lines[r.line].text} ({got.lines[r.line].role})</p></div>}
        {got && <div><h3>Job words the checker knows</h3>
          {got.terms.length === 0 ? <p>None found in this job text.</p> : <ul className="terms">{got.terms.map((t) => <li key={t}>
            <b>{t}</b> {r?.honest.includes(t) ? "used honestly" : r?.said.includes(t) ? "used without support" : got.reachable.includes(t) ? "could be used, the resume supports it" : "not in the resume, leave it out"}</li>)}</ul>}</div>}
      </div>
    </section>
  </>;
}
