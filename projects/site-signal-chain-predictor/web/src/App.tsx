import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import { BriefPanel } from "./BriefPanel";
import { Records } from "./Records";
import type { Analysis, Raw, Summary } from "./types";
import { chain, change, counted } from "./view";

export function App() {
  const [sites, setSites] = useState<Summary[]>([]);
  const [siteId, setSiteId] = useState("quarry");
  const [raw, setRaw] = useState<Raw>();
  const [results, setResults] = useState<Record<string, Analysis>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [version, setVersion] = useState(0);

  const run = useCallback(async (work: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    let current = true;
    run(async () => {
      const [list, site] = await Promise.all([call<Summary[]>("/api/sites"), call<Raw>(`/api/sites/${siteId}`)]);
      if (!current) return;
      setSites(list);
      setRaw(site);
    });
    return () => void (current = false);
  }, [siteId, version, run]);

  const result = results[siteId];
  const site = result ?? (raw?.id === siteId ? raw : undefined);

  const analyse = (action: "connect" | "next-week") =>
    run(async () => {
      const got = await call<Analysis>(`/api/sites/${siteId}/${action}`, undefined, "POST");
      setResults((all) => ({ ...all, [got.id]: got }));
      setSites(await call<Summary[]>("/api/sites"));
    });

  const reset = () =>
    run(async () => {
      await call("/api/reset", undefined, "POST");
      setResults({});
      setSiteId("quarry");
      setVersion((v) => v + 1);
    });

  return (
    <main>
      <header>
        <div>
          <h1>Which lots get a new building next?</h1>
          <p>Deeds, listings, court dockets and city minutes, joined into one chain per site. All places and records are invented.</p>
        </div>
        <button className="quiet" disabled={busy} onClick={reset}>Reset sample data</button>
      </header>

      <nav aria-label="Sites">
        {sites.map((s) => (
          <button key={s.id} className={`site ${s.id === siteId ? "selected" : ""}`} aria-pressed={s.id === siteId}
            onClick={() => setSiteId(s.id)}>
            <b>{s.name}</b>
            <small>
              {s.count} records
              {results[s.id] && <> · <span className={`badge ${results[s.id].band}`}>{results[s.id].score} {results[s.id].band}</span></>}
            </small>
          </button>
        ))}
      </nav>

      {error && <p role="alert">{error}</p>}
      {!site ? <p>Loading records…</p> : (
        <section className="panel" key={site.id}>
          <h2>{site.name}</h2>
          <p className="kind">{site.kind}. Records received by {site.as_of}.</p>

          {!result ? (
            <div className="question">
              <p><strong>{site.records.length} records. How many real events, and do they add up to a project?</strong></p>
              <button disabled={busy} onClick={() => analyse("connect")}>Connect signals</button>
            </div>
          ) : (
            <>
              <div className="verdict">
                <div className={`score ${result.band}`}>
                  <strong>{result.score}</strong><span>out of 100</span><b>{result.band}</b>
                </div>
                <div>
                  <p><strong>{result.records.length} records are {counted(result.records)} counted events.</strong> {change(result.previous_score, result.score)}</p>
                  {result.limit && <p>{result.limit}.</p>}
                  {result.links.map((l) => (
                    <p key={l.agent} className="link">
                      <b>Hidden link:</b> lots {l.lots.join(" and ")} were bought under different company names that share
                      one address ({l.agent}). Records {l.records.join(", ")}. Weight +{l.points}.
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
              <div className="actions">
                <button disabled={busy || !result.more} onClick={() => analyse("next-week")}>Pull next week's records</button>
                <span>{result.more ? "" : "No newer records for this site."}</span>
              </div>
            </>
          )}

          <Records records={site.records} kinds={result?.kinds} />
          {result && <BriefPanel key={`${result.id}-${result.week}-${version}`} siteId={result.id} />}
        </section>
      )}
      <footer>
        Weights are set by hand and are not a forecast. <a href="/docs">API reference</a>
      </footer>
    </main>
  );
}
