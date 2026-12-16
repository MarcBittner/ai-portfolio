"use client";

import { useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import { START_HINT, fundSwitchReset, sourceAfterNav, tabHint } from "@/lib/hints";

type Tab = "search" | "profile" | "crm" | "audit";
interface Evidence { source: string; kind: string; date: string; snippet: string; start: number; end: number; stale: boolean }
interface Chip { field: string; label: string; status: "supported" | "not_found"; value: string | null; confidence: number | null; evidence: Evidence | null }
interface Result { rank: number; id: string; name: string; sector: string; score: number; reason: string; chips: Chip[]; stale: boolean }
interface SearchOut { query: string; parser: { tier: string; note: string; criteria: { label: string }[]; rejected: { reason: string }[] }; results: Result[]; excluded: number }
interface Bundle { guided_queries: string[]; funds: { id: string; name: string }[]; counts: Record<string, number>; companies: { id: string; name: string; sector: string }[] }
interface Field { field: string; value: string | null; confidence: number | null; evidence: Evidence | null }
interface Profile {
  company: { id: string; name: string; sector: string };
  freshness: { label: string; newest: string; age_days: number };
  fields: Field[];
  timeline: { date: string; kind: string; summary: string; source: string; changed: boolean }[];
  changes: { since: string; website_added: string[]; new_events: string[] };
}
interface Source { id: string; kind: string; date: string; title: string; paras: string[] }
interface FieldState { value: string | null; status: string; confidence: number | null; evidence: Evidence | null; note: string | null }
interface CrmRow { n: number; name: string; match: { name: string; score: number } | null; fields: { stage: FieldState; hq: FieldState } }
interface Crm { rows: CrmRow[]; summary: { rows: number; filled: number; review: number; not_found: number; given: number }; open_queue: number }
interface QItem { key: string; company: string; field: string; proposed: string | null; confidence: number | null; reason: string; status: string; value: string | null }
interface Audit { chain_ok: boolean; entries: { ts: number; actor: string; action: string; target: string; hash: string; prev: string }[] }

const TABS: [Tab, string][] = [["search", "Intent search"], ["profile", "Living profile"], ["crm", "CRM enrichment"], ["audit", "Audit log"]];

function useSid(): string {
  const [sid, setSid] = useState("anon");
  useEffect(() => {
    try {
      let s = sessionStorage.getItem("sid");
      if (!s) {
        s = Math.random().toString(36).slice(2, 12);
        sessionStorage.setItem("sid", s);
      }
      setSid(s);
    } catch {
      setSid("anon");
    }
  }, []);
  return sid;
}

const conf = (c: number | null) => (c === null ? "" : ` ${Math.round(c * 100)}%`);

export default function Workbench() {
  const sid = useSid();
  const [fund, setFund] = useState("fund-a");
  const [tab, setTab] = useState<Tab>("search");
  const [query, setQuery] = useState("");
  const [out, setOut] = useState<SearchOut | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [src, setSrc] = useState<{ data: Source; mark?: Evidence } | null>(null);
  const [crm, setCrm] = useState<Crm | null>(null);
  const [queue, setQueue] = useState<QItem[]>([]);
  const [audit, setAudit] = useState<Audit | null>(null);
  const [fix, setFix] = useState<Record<string, string>>({});
  const [look, setLook] = useState(START_HINT);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const api = useCallback(
    async <T,>(path: string, body?: unknown, f = fund): Promise<T> => {
      const r = await fetch(path, {
        method: body === undefined ? "GET" : "POST",
        headers: { "content-type": "application/json", "x-session": sid, "x-tenant": f },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error((j as { detail?: string }).detail ?? `HTTP ${r.status}`);
      return j as T;
    },
    [sid, fund],
  );

  const bundle = useQuery({ queryKey: ["bundle"], queryFn: async () => (await fetch("/api/bundle")).json() as Promise<Bundle> });
  const guided = bundle.data?.guided_queries ?? [];

  const run = useCallback(async (fn: () => Promise<void>) => {
    setErr("");
    setBusy(true);
    try {
      await fn();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }, []);

  const loadWorkspace = useCallback(
    async (f: string) => {
      const [c, q, a] = await Promise.all([api<Crm>("/api/crm", undefined, f), api<{ items: QItem[] }>("/api/queue", undefined, f), api<Audit>("/api/audit", undefined, f)]);
      setCrm(c); setQueue(q.items); setAudit(a);
    },
    [api],
  );

  useEffect(() => {
    if (sid !== "anon") run(() => loadWorkspace(fund));
  }, [sid, fund, run, loadWorkspace]);

  const search = (q: string, mode = "rules") =>
    run(async () => {
      setQuery(q);
      setTab("search");
      setSrc(null);
      setOut(await api<SearchOut>(`/api/search?q=${encodeURIComponent(q)}&mode=${mode}`));
      setAudit(await api<Audit>("/api/audit"));
    });

  const openSource = (e: Evidence) =>
    run(async () => {
      setSrc({ data: await api<Source>(`/api/source/${e.source}`), mark: e });
    });

  const openProfile = (id: string) =>
    run(async () => {
      setTab("profile");
      setSrc((cur) => sourceAfterNav(cur, { type: "company" }));
      setProfile(await api<Profile>(`/api/company/${id}`));
    });

  const upload = (body: { sample?: boolean; csv?: string }) =>
    run(async () => {
      setTab("crm");
      setSrc(null);
      setCrm(await api<Crm>("/api/crm", body));
      setQueue((await api<{ items: QItem[] }>("/api/queue")).items);
      setAudit(await api<Audit>("/api/audit"));
    });

  const review = (key: string, action: string) =>
    run(async () => {
      await api("/api/review", { key, action, value: fix[key] ?? null, actor: "reviewer" });
      await loadWorkspace(fund);
    });

  const reset = () =>
    run(async () => {
      await api("/api/reset", {});
      setOut(null); setProfile(null); setSrc(null);
      await loadWorkspace(fund);
    });

  const switchFund = (id: string) => {
    const r = fundSwitchReset<{ data: Source; mark?: Evidence }>(id);
    setSrc(r.src);
    setErr(r.err);
    setLook(r.look);
    setFund(id);
  };

  const steps = [
    { label: "1. Run the intent query", fn: () => { setLook("Companies come back ranked. A company whose stage no source states shows a dashed not found chip and sits lower."); return search(guided[0] ?? "cybersecurity companies that have raised a series A"); } },
    { label: "2. Open a chip's source", fn: () => {
      setLook("The exact snippet is highlighted in the page it came from, with its date.");
      const e = out?.results.flatMap((r) => r.chips).find((c) => c.evidence && c.field === "stage")?.evidence;
      return e ? openSource(e) : search(guided[0]).then(() => setErr("Run step 1 first, then open a chip."));
    } },
    { label: "3. Open a living profile", fn: () => { setLook("Timeline, freshness badge, confidence per field and what changed since the last refresh."); return openProfile(out?.results[0]?.id ?? "c01"); } },
    { label: "4. Upload the 20-row CSV", fn: () => { setLook("Stage and HQ were blank. Filled fields show their source and confidence; low-confidence ones wait in the review queue."); return upload({ sample: true }); } },
    { label: "5. Switch to Fund B", fn: () => { switchFund("fund-b"); setTab("crm"); } },
  ];

  const chipBtn = (c: Chip, i: number) =>
    c.status === "supported" && c.evidence ? (
      <button key={i} data-chip className={`chip ok${c.evidence.stale ? " stale" : ""}`} onClick={() => openSource(c.evidence!)} title={`${c.evidence.kind} dated ${c.evidence.date}`}>
        {c.label}{c.value && c.field !== "sector" ? `: ${c.value}` : ""} · {c.evidence.date}{c.evidence.stale ? " (stale)" : ""}
      </button>
    ) : (
      <span key={i} className="chip nf">{c.label}: not found</span>
    );

  return (
    <>
      <section className="tryit" aria-label="Try this">
        <span className="tryit-k">Try this (about 3 minutes)</span>
        {steps.map((s) => (
          <button key={s.label} disabled={busy} onClick={s.fn}>{s.label}</button>
        ))}
        <span className="fund">
          Workspace:{" "}
          {(bundle.data?.funds ?? [{ id: "fund-a", name: "Fund A" }, { id: "fund-b", name: "Fund B" }]).map((f) => (
            <button key={f.id} id={f.id === "fund-a" ? "fund-a" : "fund-b"} className={fund === f.id ? "pri" : ""} onClick={() => switchFund(f.id)}>{f.name}</button>
          ))}{" "}
          <button onClick={reset}>Reset this session</button>
        </span>
        <p className="tryit-look">{look}</p>
        {err && <p className="tryit-look bad" role="alert">{err}</p>}
      </section>

      <main className="grid">
        <div className="card">
          <div className="tabs" role="tablist">
            {TABS.map(([t, l]) => (
              <button key={t} role="tab" aria-selected={tab === t} data-tab={t} className={tab === t ? "on" : ""} onClick={() => { setSrc((cur) => sourceAfterNav(cur, { type: "tab", from: tab, to: t })); setTab(t); setLook(tabHint(t, fund)); }}>{l}</button>
            ))}
          </div>

          {tab === "search" && (
            <div data-t="search">
              <form className="chips" onSubmit={(e) => { e.preventDefault(); search(query || guided[0] || ""); }}>
                <input id="q-input" type="text" className="q" aria-label="Intent" value={query} placeholder={guided[0] ?? "cybersecurity companies that have raised a series A"} onChange={(e) => setQuery(e.target.value)} />
                <button id="q-go" type="submit" className="pri" disabled={busy}>Search</button>
                <button type="button" id="q-model" disabled={busy} onClick={() => search(query || guided[0] || "", "model")}>Propose criteria with a model</button>
              </form>
              <div className="chips">
                {guided.map((g) => (<button key={g} onClick={() => search(g)}>{g}</button>))}
              </div>
              {out && (
                <>
                  <p className="sm"><span className="b ok">{out.parser.tier}</span> {out.parser.note} Criteria: {out.parser.criteria.map((c) => c.label).join(" · ")}. {out.excluded} companies were excluded because a source contradicts a criterion.</p>
                  {out.parser.rejected.map((r, i) => (<p key={i} className="sm bad">Dropped model proposal: {r.reason}</p>))}
                  <table>
                    <thead><tr><th>#</th><th>Company</th><th>Why it fits, with sources</th></tr></thead>
                    <tbody>
                      {out.results.map((r) => (
                        <tr key={r.id}>
                          <td className="rank">{r.rank}</td>
                          <td><a className="lnk" data-open={r.id} onClick={() => openProfile(r.id)}>{r.name}</a><div className="dim sm">score {r.score}</div></td>
                          <td><div className="sm">{r.reason}</div>{r.chips.map(chipBtn)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {out.results.length === 0 && <p>No company matches every criterion.</p>}
                </>
              )}
              {!out && <p className="dim">Results appear here. {bundle.data ? `${bundle.data.counts.companies} synthetic companies, ${bundle.data.counts.reports} investor reports, ${bundle.data.counts.jobs} job postings.` : ""}</p>}
            </div>
          )}

          {tab === "profile" && (
            <div data-t="profile">
              <h3>Pick a company</h3>
              <div className="chips">
                {(bundle.data?.companies ?? []).map((c) => (<button key={c.id} data-company={c.id} className={profile?.company.id === c.id ? "pri" : ""} onClick={() => openProfile(c.id)}>{c.name}</button>))}
              </div>
              {profile && (
                <>
                  <h3>{profile.company.name} <span className={`b ${profile.freshness.label === "fresh" ? "ok" : profile.freshness.label === "aging" ? "warn" : "bad"}`}>{profile.freshness.label}: newest source {profile.freshness.newest}, {profile.freshness.age_days} days old</span></h3>
                  <table>
                    <thead><tr><th>Field</th><th>Value</th><th>Confidence</th><th>Source</th></tr></thead>
                    <tbody>
                      {profile.fields.map((f) => (
                        <tr key={f.field}>
                          <td>{f.field}</td>
                          <td>{f.value ?? <span className="nf">not found</span>}</td>
                          <td>{f.confidence === null ? "" : `${Math.round(f.confidence * 100)}%`}</td>
                          <td>{f.evidence ? <a className="lnk" onClick={() => openSource(f.evidence!)}>{f.evidence.source} · {f.evidence.date}</a> : ""}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <h3>What changed since the last refresh ({profile.changes.since})</h3>
                  {profile.changes.website_added.length === 0 && profile.changes.new_events.length === 0 && <p className="dim sm">Nothing new.</p>}
                  {profile.changes.website_added.map((a, i) => (<p key={i} className="sm chg">Website added: {a}</p>))}
                  <h3>Timeline</h3>
                  <div className="tl">
                    {profile.timeline.map((t, i) => (
                      <p key={i} className="sm"><span className={t.changed ? "chg" : "dim"}>{t.date}{t.changed ? " (new)" : ""}</span> · {t.kind}: {t.summary.length > 140 ? t.summary.slice(0, 140) + "..." : t.summary} <a className="lnk" onClick={() => openSource({ source: t.source, kind: t.kind, date: t.date, snippet: "", start: 0, end: 0, stale: false })}>open</a></p>
                    ))}
                  </div>
                </>
              )}
            </div>
          )}

          {tab === "crm" && (
            <div data-t="crm">
              <p className="sm">Workspace: <b>{fund === "fund-a" ? "Fund A" : "Fund B"}</b>. {fund === "fund-a" ? "Rows uploaded here are invisible to Fund B." : "This is Fund B's own 3-row watchlist; Fund A's rows are not visible."}</p>
              <div className="chips">
                <button id="crm-sample" className="pri" disabled={busy} onClick={() => upload({ sample: true })}>Upload the 20-row sample CSV</button>
                <label className="sm dim">or paste CSV (name,website,stage,hq)
                  <textarea rows={3} aria-label="CSV" onBlur={(e) => e.target.value.trim() && upload({ csv: e.target.value })} />
                </label>
              </div>
              {crm && crm.rows.length > 0 && (
                <>
                  <p className="sm">{crm.summary.rows} rows · <b>{crm.summary.filled}</b> fields filled with provenance · <b>{crm.summary.review}</b> low-confidence fields in review · <b>{crm.summary.not_found}</b> not found · {crm.open_queue} open in the queue</p>
                  <table>
                    <thead><tr><th>#</th><th>Row</th><th>Stage</th><th>HQ</th></tr></thead>
                    <tbody>
                      {crm.rows.map((r) => (
                        <tr key={r.n}>
                          <td>{r.n}</td>
                          <td>{r.name}{r.match && r.match.name !== r.name ? <div className="dim sm">matched {r.match.name} ({Math.round(r.match.score * 100)}%)</div> : null}{!r.match && <div className="nf sm">no match</div>}</td>
                          {(["stage", "hq"] as const).map((k) => {
                            const f = r.fields[k];
                            return (
                              <td key={k}>
                                {f.value ?? <span className="nf">{f.status === "rejected" ? "rejected" : "not found"}</span>}
                                <span className={`b ${f.status === "filled" || f.status === "approved" || f.status === "corrected" ? "ok" : f.status === "review" ? "warn" : f.status === "given" ? "" : "bad"}`}>{f.status}{conf(f.confidence)}</span>
                                {f.evidence && <a className="lnk sm" onClick={() => openSource(f.evidence!)}> {f.evidence.source}</a>}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </>
              )}
              <h3>Review queue ({queue.filter((q) => q.status === "open").length} open)</h3>
              {queue.map((q) => (
                <div className="item" key={q.key}>
                  <h4>{q.company}: {q.field} {q.status !== "open" && <span className="b ok">{q.status}: {q.value ?? "cleared"}</span>}</h4>
                  <div className="sm">Proposed: {q.proposed ?? "nothing"}{conf(q.confidence)} · {q.reason}</div>
                  {q.status === "open" && (
                    <form onSubmit={(e) => { e.preventDefault(); review(q.key, "correct"); }}>
                      {q.proposed && <button type="button" onClick={() => review(q.key, "approve")}>Approve proposed</button>}
                      <input type="text" aria-label="Corrected value" placeholder="value" value={fix[q.key] ?? ""} onChange={(e) => setFix({ ...fix, [q.key]: e.target.value })} />
                      <button type="submit">Correct</button>
                      <button type="button" onClick={() => review(q.key, "reject")}>Reject</button>
                    </form>
                  )}
                </div>
              ))}
            </div>
          )}

          {tab === "audit" && (
            <div data-t="audit">
              <div className={`banner ${audit?.chain_ok ? "pass" : "fail"}`}>{audit?.chain_ok ? "Hash chain verifies" : "Hash chain broken"} for {fund === "fund-a" ? "Fund A" : "Fund B"} ({audit?.entries.length ?? 0} entries)</div>
              <table>
                <thead><tr><th>Actor</th><th>Action</th><th>Target</th><th>Hash</th></tr></thead>
                <tbody>
                  {(audit?.entries ?? []).slice().reverse().map((e, i) => (
                    <tr key={i}><td>{e.actor}</td><td>{e.action}</td><td className="sm">{e.target}</td><td className="mono sm">{e.hash.slice(0, 10)}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="card src" data-t="source">
          <h3>Source</h3>
          {!src && <p className="dim">Open any chip or source link to see the exact passage, highlighted, with its date. Sources are synthetic.</p>}
          {src && (
            <>
              <p className="sm"><b>{src.data.title}</b> <span className="b">{src.data.kind}</span> <span className="b">dated {src.data.date}</span> <span className="b warn">synthetic</span></p>
              {src.data.paras.map((p, i) => {
                const k = src.mark?.snippet ? p.indexOf(src.mark.snippet) : -1;
                return k >= 0 ? (
                  <p key={i} className="sm">{p.slice(0, k)}<mark>{src.mark!.snippet}</mark>{p.slice(k + src.mark!.snippet.length)}</p>
                ) : (
                  <p key={i} className="sm">{p}</p>
                );
              })}
            </>
          )}
        </div>
      </main>
    </>
  );
}
