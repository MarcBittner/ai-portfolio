import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { BriefPanel } from "./BriefPanel";
import { RecordTable } from "./RecordTable";
import type { Board, Records } from "./types";
import { addressOf, chain, change, list, placeOf, tally, workedOut } from "./view";
import type { Place } from "./view";

export function App() {
  const [start, setStart] = useState<Records>();
  const [boards, setBoards] = useState<Record<number, Board>>({});
  const [place, setPlace] = useState<Place>({ site: "", week: null });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const newest = useRef(0);

  const show = useCallback(async (next: Place, push: boolean) => {
    const turn = ++newest.current;
    setBusy(true);
    setError("");
    try {
      const week = next.week;
      const board = week === null ? undefined : await call<Board>("/api/connect", { week });
      if (turn !== newest.current) return;
      if (board) setBoards((all) => ({ ...all, [board.week]: board }));
      if (push) history.pushState(null, "", addressOf(next));
      setPlace(next);
    } catch (e) {
      if (turn === newest.current) setError((e as Error).message);
    } finally {
      if (turn === newest.current) setBusy(false);
    }
  }, []);

  const load = useCallback(async () => {
    setError("");
    try {
      const got = await call<Records>("/api/records");
      setStart(got);
      const here = placeOf(location.search, got.sites.map((s) => s.id), got.last_week);
      setPlace({ ...here, week: null });
      await show(here, false);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [show]);

  useEffect(() => void load(), [load]);

  useEffect(() => {
    if (!start) return;
    const back = () => void show(placeOf(location.search, start.sites.map((s) => s.id), start.last_week), false);
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, [start, show]);

  const pick = (site: string) => {
    if (site === place.site) return;
    const next = { ...place, site };
    history.pushState(null, "", addressOf(next));
    setPlace(next);
    setError("");
  };

  const board = place.week === null ? undefined : boards[place.week];
  const result = board?.sites.find((s) => s.id === place.site);
  const site = result ?? start?.sites.find((s) => s.id === place.site);
  const sum = result && workedOut(result.records, result.links);

  return (
    <main>
      <header>
        <div>
          <h1>Which lots get a new building next?</h1>
          <p>
            For architects, engineers and builders who want to call before a project is announced. This joins scattered
            public records about a site, scores the site and shows every step. All places and records are invented.
          </p>
        </div>
        {board && (
          <button className="quiet" disabled={busy} onClick={() => show({ site: start!.sites[0].id, week: null }, true)}>
            Reset sample data
          </button>
        )}
      </header>

      {error && (
        <div role="alert">
          <p>{error}</p>
          {!start && <button onClick={load}>Try again</button>}
        </div>
      )}
      {!start && !error && <p>Loading records…</p>}

      {start && (
        <nav aria-label="Sites">
          {(board ?? start).sites.map((s) => {
            const scored = board?.sites.find((b) => b.id === s.id);
            return (
              <button key={s.id} className={`site ${s.id === place.site ? "selected" : ""}`} aria-pressed={s.id === place.site}
                disabled={busy} onClick={() => pick(s.id)}>
                <b>{s.name}</b>
                <small>
                  {s.records.length} records
                  {scored && <> <span className={`badge ${scored.band}`}>{scored.score} {scored.band}</span></>}
                </small>
              </button>
            );
          })}
        </nav>
      )}

      {start && site && (
        <section className="panel">
          <h2>{site.name}</h2>
          <p className="kind">{site.kind}. Records received by {(board ?? start).as_of}.</p>

          {!result || !board || !sum ? (
            <div className="question">
              <p><strong>{site.records.length} records. How many real events are they, and do they point to a project?</strong></p>
              <button disabled={busy} onClick={() => show({ ...place, week: 0 }, true)}>
                {busy ? "Connecting…" : "Connect signals"}
              </button>
            </div>
          ) : (
            <>
              <div className="verdict">
                <div className={`score ${result.band}`}>
                  <strong>{result.score}</strong><span>out of 100</span><b>{result.band}</b>
                </div>
                <div>
                  <p><strong>{tally(result.records)}</strong> {change(result.previous_score, result.score)}</p>
                  {result.limit && <p><b>Limit:</b> {result.limit}.</p>}
                  {result.links.map((l) => (
                    <p key={l.agent} className="link">
                      <b>Hidden link:</b> lots {list(l.lots)} were bought by companies that share one registered
                      agent ({l.agent}). Only {l.companies} companies use it, so one buyer is likely. Records {list(l.records)},
                      weight {l.points}.
                    </p>
                  ))}
                  {result.not_links.map((l) => (
                    <p key={l.agent} className="link off">
                      <b>Not a link:</b> lots {list(l.lots)} also share an agent ({l.agent}). But {l.companies.toLocaleString("en-US")} companies
                      use it, so it is a filing service and says nothing about the buyer. Records {list(l.records)}.
                    </p>
                  ))}
                </div>
              </div>
              <ol className="chain">
                {chain(result.records, result.links).map((step) => (
                  <li key={step.label} className={step.records.length ? "on" : ""}>
                    <b>{step.label}</b>
                    <span>{step.records.join(", ") || "nothing yet"}</span>
                  </li>
                ))}
              </ol>
              <details>
                <summary>How the score is worked out</summary>
                <p>
                  Start with 100 points of doubt. Each counted record or link takes away its weight, in percent, from the
                  doubt that is left. The score is what has been taken away.
                </p>
                <p>{sum.sum} = {sum.left} left. 100 − {sum.left} gives {sum.score}{sum.score !== result.score && `, held at ${result.score} by the limit above`}.</p>
                <p>
                  Pursue starts at {board.bands.Pursue}, Watch at {board.bands.Watch}. People set the weights by hand. The
                  score puts sites in order. It is not a measured probability.
                </p>
              </details>
              <div className="actions">
                {board.week < board.last_week ? (
                  <button disabled={busy} onClick={() => show({ ...place, week: board.week + 1 }, true)}>
                    {busy ? "Pulling records…" : "Pull next week's records"}
                  </button>
                ) : <span>This was the last week of sample records.</span>}
              </div>
              <BriefPanel key={`${result.id}-${board.week}`} siteId={result.id} week={board.week} band={result.band} />
            </>
          )}

          <h3>Records</h3>
          <RecordTable records={site.records} kinds={board?.kinds} />
        </section>
      )}
      <footer><a href="/docs">API reference</a></footer>
    </main>
  );
}
