import { useEffect, useState } from "react";
import { call } from "./api";
import type { Check, Lang, Page } from "./types";
import { WORDS } from "./words";

type Kept = { page: Page; text: string; checks: Check[]; stale: boolean };
/** The page as last seen for each bid and language, so that looking at another screen does not lose the wording. */
const kept = new Map<string, Kept>();

export function PageTab({ body, lang, model, hopeless, explain }: { body: object; model: boolean; hopeless: boolean; lang: Lang; explain: (e: unknown) => string[] }) {
  const t = WORDS[lang];
  const key = JSON.stringify(body), was = kept.get(key);
  const [page, setPage] = useState<Page | null>(was?.page ?? null);
  const [text, setText] = useState(was?.text ?? "");
  const [checks, setChecks] = useState<Check[]>(was?.checks ?? []);
  const [stale, setStale] = useState(was?.stale ?? false);
  useEffect(() => { if (page) kept.set(key, { page, text, checks, stale }); }, [key, page, text, checks, stale]);
  const [busy, setBusy] = useState(false);
  const [problems, setProblems] = useState<string[]>([]);
  const run = async (job: () => Promise<void>) => {
    setBusy(true);
    try { await job(); setProblems([]); setStale(false); } catch (e) { setProblems(explain(e)); }
    setBusy(false);
  };
  const write = () => run(async () => { const p = await call<Page>("/api/page", body); setPage(p); setText(p.text); setChecks(p.checks); });
  const check = () => run(async () => { setChecks((await call<{ checks: Check[] }>("/api/page/check", { ...body, text })).checks); });
  if (hopeless) return <section><h2>{t.screen.page.name}</h2><p>{t.noPage}</p></section>;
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
