import { useEffect } from "react";
import { Art } from "./Art";
import type { Locale } from "./core/contract";
import type { Load } from "./useChapter";

type Props = {
  load: Load;
  retry: () => void;
  mode: string;
  setMode: (m: string) => void;
  page: number;
  setPage: (n: number) => void;
  lang: Locale;
  setLang: (l: Locale) => void;
};

export function Reader({ load, retry, mode, setMode, page, setPage, lang, setLang }: Props) {
  const total = load.state === "ready" ? load.chapter.pages.length : 0;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLSelectElement || !total) return;
      // Manga reads right to left, so the left arrow moves forward.
      if (e.key === "ArrowLeft") setPage(Math.min(total, page + 1));
      if (e.key === "ArrowRight") setPage(Math.max(1, page - 1));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [page, total, setPage]);

  return (
    <section className="card" aria-labelledby="reader-h">
      <h2 id="reader-h">1. Read on the web</h2>
      <div className="controls">
        <label>
          Partner API
          <select value={mode} onChange={(e) => setMode(e.target.value)}>
            <option value="healthy">Healthy</option>
            <option value="slow">Slow</option>
            <option value="empty">No pages yet</option>
            <option value="error">Down</option>
            <option value="changed">Renamed a field</option>
          </select>
        </label>
        <label>
          Language
          <select value={lang} onChange={(e) => setLang(e.target.value as Locale)}>
            <option value="en">English</option>
            <option value="es">Español</option>
          </select>
        </label>
      </div>

      {load.state === "loading" && (
        <div role="status" className="skeleton">
          <span>Loading chapter…</span>
        </div>
      )}
      {load.state === "error" && (
        <div role="alert" className="notice bad">
          <strong>Could not load the chapter.</strong> {load.message} Your place is saved.
          <button onClick={retry}>Try again</button>
        </div>
      )}
      {load.state === "broken" && (
        <div role="alert" className="notice bad">
          <strong>The partner response does not match the agreed shape.</strong> Nothing half-drawn is shown.
          <ul>
            {load.problems.slice(0, 3).map((p) => (
              <li key={p}><code>{p}</code></li>
            ))}
          </ul>
          {load.problems.length > 3 && <p>and {load.problems.length - 3} more. Send this list to the team that owns the API.</p>}
        </div>
      )}
      {load.state === "empty" && (
        <div role="status" className="notice">This chapter has no pages yet. It will appear here when it is published.</div>
      )}
      {load.state === "ready" && (
        <>
          <h3 lang="en">
            {load.chapter.series}, chapter {load.chapter.chapter}: {load.chapter.title}
          </h3>
          <ol className="page" aria-label={`Page ${page} of ${total}`}>
            {load.chapter.pages[page - 1].panels.map((panel) => (
              <li key={panel.alt}>
                <figure>
                  <Art scene={panel.scene} />
                  <span className="sr">{panel.alt}</span>
                  <figcaption lang={lang}>{panel[lang]}</figcaption>
                </figure>
              </li>
            ))}
          </ol>
          <nav className="pager" aria-label="Pages">
            <button onClick={() => setPage(page + 1)} disabled={page === total}>← Next page</button>
            <span aria-live="polite">Page {page} of {total}</span>
            <button onClick={() => setPage(page - 1)} disabled={page === 1}>Previous page →</button>
          </nav>
          <p className="hint">Manga order: next is on the left. Arrow keys work too.</p>
        </>
      )}
    </section>
  );
}
