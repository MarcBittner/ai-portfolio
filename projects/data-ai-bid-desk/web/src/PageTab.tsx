import { useState } from "react";
import { call } from "./api";
import type { Check, Lang, Page } from "./types";
import { WORDS } from "./words";

export function PageTab({ body, lang, model, explain }: { body: object; model: boolean; lang: Lang; explain: (e: unknown) => string[] }) {
  const t = WORDS[lang];
  const [page, setPage] = useState<Page | null>(null);
  const [text, setText] = useState("");
  const [checks, setChecks] = useState<Check[]>([]);
  const [stale, setStale] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problems, setProblems] = useState<string[]>([]);
  const run = async (job: () => Promise<void>) => {
    setBusy(true);
    try { await job(); setProblems([]); setStale(false); } catch (e) { setProblems(explain(e)); }
    setBusy(false);
  };
  const write = () => run(async () => { const p = await call<Page>("/api/page", body); setPage(p); setText(p.text); setChecks(p.checks); });
  const check = () => run(async () => { setChecks((await call<{ checks: Check[] }>("/api/page/check", { ...body, text })).checks); });
  const failed = checks.filter((c) => !c.ok).length;
  return (
    <section>
      <h2>{t.screen.page.name}</h2>
      <p>{t.pageIntro}{model && ` ${t.toModel}`}</p>
      {!page && <button className="main" disabled={busy} onClick={() => void write()}>{busy ? t.writing : t.write}</button>}
      {page && (
        <div className="split page">
          <div>
            <p><b>{t.source[page.why]}</b></p>
            {page.refused && <details><summary>{t.refusedShow}</summary><p className="refused">{page.refused.text}</p></details>}
            <label className="field"><span>{t.edit}</span><textarea rows={17} maxLength={6000} value={text} onChange={(e) => { setText(e.target.value); setStale(true); }} /></label>
            <p className="buttons"><button className="main" disabled={busy} onClick={() => void check()}>{t.check}</button>
              <button disabled={busy} onClick={() => { setText((text + t.slipText).slice(0, 6000)); setStale(true); }}>{t.slip}</button>
              <button disabled={busy} onClick={() => void write()}>{busy ? t.writing : t.again}</button></p>
          </div>
          <div>
            <p role="status" className={`state ${stale ? "" : failed ? "bad" : "good"}`}><b>{stale ? t.stale : failed ? t.bad(failed) : t.good}</b></p>
            <ul className={`checks ${stale ? "stale" : ""}`}>
              {checks.map((c) => <li key={c.code} className={c.ok ? "" : "bad"}><b>{c.ok ? t.ok : t.failed}</b> <span>{t.checks[c.code]}{!c.ok && c.detail && <small>{c.detail}</small>}</span></li>)}
            </ul>
          </div>
        </div>
      )}
      {problems.length > 0 && <div className="alert" role="alert">{problems.join(" ")}</div>}
    </section>
  );
}
