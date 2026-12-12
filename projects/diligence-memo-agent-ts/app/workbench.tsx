"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useState } from "react";
import type { Answer } from "@/lib/ask";
import type { Claim } from "@/lib/extract";
import type { EvalResult } from "@/lib/evalrun";
import type { QueueItem } from "@/lib/store";

type Tab = "search" | "terms" | "ask" | "queue" | "memo" | "eval";
interface DocInfo { id: string; title: string; type: string; pages: { scan: boolean; rotation: number; repaired_chars: number; redactions: Record<string, number> }[] }
interface Bundle { tenant: string; project: string; guided_questions: string[]; docs: DocInfo[] }
interface PageData { doc: string; title: string; page: number; pages: number; text: string; scan: boolean; rotation: number; repaired_chars: number; redactions: Record<string, number> }
interface Span { doc: string; page: number; start?: number; end?: number }
interface SearchHit { doc: string; doc_title: string; type: string; page: number; start: number; end: number; heading: string; text: string; fused: number; bm25: number; cosine: number }
interface MemoData { project: string; summary: string; summary_label: { note: string }; open_items: number; signoff: string; sections: { name: string; rows: { kind: string; text: string; cite?: string; doc?: string | null; page?: number | null }[] }[] }
interface AuditData { chain_ok: boolean; entries: { ts: number; actor: string; action: string; target: string; hash: string }[] }
type QueueRow = QueueItem & { hint: { doc: string; page: number } | null };

const TABS: [Tab, string][] = [["search", "Search"], ["terms", "Terms"], ["ask", "Ask"], ["queue", "Review queue"], ["memo", "IC memo"], ["eval", "Eval"]];
const SEARCHES = ["interconnection security letter of credit", "ground rent per acre", "who can terminate the lease", "decommissioning bond"];
const FUNDS = [["demo-fund", "Fund A (8 documents)"], ["other-fund", "Fund B (1 document)"]];

const OK = ["found", "approved", "corrected"];
const money = (n: number | null | undefined) => (n === null || n === undefined ? "-" : n.toFixed(3));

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

export default function Workbench() {
  const sid = useSid();
  const qc = useQueryClient();
  const [tenant, setTenant] = useState("demo-fund");
  const [tab, setTab] = useState<Tab>("search");
  const [bundle, setBundle] = useState<Bundle | null>(null);
  const [claims, setClaims] = useState<Claim[]>([]);
  const [summary, setSummary] = useState("");
  const [sel, setSel] = useState<number | null>(null);
  const [page, setPage] = useState<{ data: PageData; span?: Span } | null>(null);
  const [q, setQ] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [sq, setSq] = useState("");
  const [hits, setHits] = useState<SearchHit[] | null>(null);
  const [memo, setMemo] = useState<MemoData | null>(null);
  const [evalRes, setEvalRes] = useState<(EvalResult & { variants: string[] }) | null>(null);
  const [look, setLook] = useState("Eight synthetic deal documents are loaded, including a sideways scan and an amendment to an amendment. Start with step 1.");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const api = useCallback(
    async <T,>(path: string, body?: unknown): Promise<T> => {
      const r = await fetch(path, {
        method: body === undefined ? "GET" : "POST",
        headers: { "content-type": "application/json", "x-session": sid, "x-tenant": tenant },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error((j as { detail?: string }).detail ?? `HTTP ${r.status}`);
      return j as T;
    },
    [sid, tenant],
  );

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

  useEffect(() => {
    setClaims([]); setSummary(""); setSel(null); setPage(null); setAnswer(null); setHits(null); setMemo(null);
    run(async () => setBundle(await api<Bundle>("/api/bundle")));
  }, [api, run]);

  const openPage = useCallback(
    (span: Span) =>
      run(async () => {
        const data = await api<PageData>(`/api/doc/${span.doc}/page/${span.page}`);
        setPage({ data, span });
      }),
    [api, run],
  );

  const extract = () =>
    run(async () => {
      const r = await api<{ claims: Claim[]; summary: { total: number; established: number; routed: number } }>("/api/extract", {});
      setClaims(r.claims);
      setSummary(`${r.summary.established} of ${r.summary.total} established with a cited page, ${r.summary.routed} routed to an expert`);
      const i = r.claims.findIndex((c) => c.term === "ground_rent");
      if (i >= 0 && r.claims[i].doc) {
        setSel(i);
        const c = r.claims[i];
        setPage({ data: await api<PageData>(`/api/doc/${c.doc}/page/${c.page}`), span: { doc: c.doc!, page: c.page!, start: c.start, end: c.end } });
      }
      qc.invalidateQueries({ queryKey: ["queue"] });
    });

  const ask = (question: string) =>
    run(async () => {
      setQ(question);
      setTab("ask");
      const r = await api<Answer>("/api/ask", { question });
      setAnswer(r);
      if (r.verdict === "answered" && r.doc && r.page) setPage({ data: await api<PageData>(`/api/doc/${r.doc}/page/${r.page}`), span: { doc: r.doc, page: r.page, start: r.start, end: r.end } });
      qc.invalidateQueries({ queryKey: ["queue"] });
    });

  const search = (query: string) =>
    run(async () => {
      setSq(query);
      setTab("search");
      setHits((await api<{ hits: SearchHit[] }>(`/api/search?q=${encodeURIComponent(query)}`)).hits);
    });

  const loadEval = (variant: string) => run(async () => setEvalRes(await api(`/api/eval?variant=${variant}`)));

  const guided = [
    { label: "1. Search the deal room", fn: () => { setLook("Hybrid BM25 plus embedding ranking, each hit with its page. Open a passage to see it highlighted."); return search("interconnection security letter of credit"); } },
    { label: "2. Extract the terms", fn: () => { setTab("terms"); setLook("Seventeen terms with page and quote. Click ground rent: the scanned second amendment opens upright with the words highlighted. Lease term says NOT FOUND, needs expert."); return extract(); } },
    { label: "3. Ask what the documents never say", fn: () => { setLook("The bundle has no decommissioning bond amount: no answer, the reason, and a new item in the review queue."); return ask("What is the decommissioning bond amount?"); } },
    { label: "4. Run the eval gate", fn: () => { setTab("eval"); setLook("Recall and false positives per document type. Press Break it: no OCR repair and the gate blocks the change."); return loadEval("full"); } },
  ];

  const text = page?.data.text ?? "";
  const s = page?.span?.start;
  const e = page?.span?.end;
  const hasSpan = s !== undefined && e !== undefined && e > s;

  return (
    <>
      <div className="tryit" role="region" aria-label="Guided examples">
        <span className="tryit-k">Try this</span>
        {guided.map((g) => (
          <button key={g.label} type="button" className="tryit-b" disabled={busy} onClick={g.fn}>{g.label}</button>
        ))}
        <label className="fund">
          Fund{" "}
          <select aria-label="Fund" value={tenant} onChange={(ev) => setTenant(ev.target.value)}>
            {FUNDS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </label>
        <p className="tryit-look" id="tryit-look">{look}</p>
      </div>
      {err && <p role="alert" className="nf" style={{ margin: "8px 22px" }}>Could not complete: {err}</p>}
      <main className="grid">
        <section className="card">
          <div className="tabs">
            {TABS.map(([t, l]) => <button key={t} type="button" className={tab === t ? "on" : ""} onClick={() => setTab(t)}>{l}</button>)}
          </div>

          {tab === "search" && (
            <div>
              <input type="text" aria-label="Search query" style={{ width: "100%" }} maxLength={200} value={sq} placeholder="Search the bundle" onChange={(ev) => setSq(ev.target.value)} onKeyDown={(ev) => ev.key === "Enter" && sq.trim() && search(sq.trim())} />
              <div className="chips">{SEARCHES.map((x) => <button key={x} type="button" onClick={() => search(x)}>{x}</button>)}</div>
              {hits && hits.length === 0 && <p className="dim">No passages.</p>}
              {hits?.map((h, i) => (
                <div className="item" key={`${h.doc}-${h.page}-${h.start}`}>
                  <h4>
                    <a className="lnk" onClick={() => openPage({ doc: h.doc, page: h.page, start: h.start, end: h.end })}>{h.doc_title} p.{h.page}</a>
                    <span className="b">#{i + 1}</span><span className="b">{h.type}</span>{h.heading && <span className="b">{h.heading}</span>}
                  </h4>
                  <div className="sm mono dim">{h.text.length > 260 ? `${h.text.slice(0, 260)}...` : h.text}</div>
                  <div className="sm dim" style={{ marginTop: 4 }}>fused {h.fused} · BM25 {h.bm25} · cosine {h.cosine}</div>
                </div>
              ))}
            </div>
          )}

          {tab === "terms" && (
            <div>
              <button className="pri" type="button" disabled={busy} onClick={extract}>Extract terms</button> <span className="dim sm">{summary}</span>
              {claims.length > 0 && (
                <table style={{ marginTop: 10 }}>
                  <thead><tr><th>Term</th><th>Value</th><th>Source</th></tr></thead>
                  <tbody>
                    {claims.map((c, i) => {
                      const ok = OK.includes(c.status);
                      return [
                        i === 0 || claims[i - 1].section !== c.section ? <tr className="sec" key={`s${c.section}`}><td colSpan={3}>{c.section}</td></tr> : null,
                        <tr key={c.term} className={`row${sel === i ? " sel" : ""}`} onClick={() => { setSel(i); if (c.doc && c.page) openPage({ doc: c.doc, page: c.page, start: c.start, end: c.end }); }}>
                          <td>{c.label} <Badge c={c} /></td>
                          <td>
                            {ok ? <b>{c.value}</b> : c.status === "confirmed_absent" ? <span className="dim">absent from the bundle</span> : <><span className="nf">NOT FOUND</span> <span className="dim sm">{c.reason}</span></>}
                          </td>
                          <td>
                            {ok && c.page ? <a className="lnk">{c.doc} p.{c.page}</a> : null}
                            {ok && c.supersedes && c.supersedes.length > 0 && <div className="dim sm">supersedes {c.supersedes.map((x) => `${x.value} (${x.doc})`).join(", ")}</div>}
                          </td>
                        </tr>,
                      ];
                    })}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {tab === "ask" && (
            <div>
              <input type="text" aria-label="Question" style={{ width: "100%", marginBottom: 8 }} maxLength={300} value={q} placeholder="Ask a question about the bundle" onChange={(ev) => setQ(ev.target.value)} onKeyDown={(ev) => ev.key === "Enter" && q.trim() && ask(q.trim())} />
              <div className="chips">{(bundle?.guided_questions ?? []).map((g) => <button key={g} type="button" onClick={() => ask(g)}>{g}</button>)}</div>
              <button className="pri" type="button" disabled={busy || !q.trim()} onClick={() => ask(q.trim())}>Ask</button>
              {answer && (
                <div className="item" style={{ marginTop: 10 }}>
                  <h4>{answer.question}</h4>
                  {answer.verdict === "answered" ? (
                    <>
                      <div><span className="b ok">answered</span> <b>{answer.answer}</b></div>
                      {answer.quote && <div className="sm mono dim" style={{ marginTop: 6 }}>&ldquo;{answer.quote}&rdquo;</div>}
                      {answer.doc && <div className="sm">Source: <a className="lnk" onClick={() => openPage({ doc: answer.doc!, page: answer.page!, start: answer.start, end: answer.end })}>{answer.doc_title ?? answer.doc} p.{answer.page}</a></div>}
                      {answer.supersedes && answer.supersedes.length > 0 && <div className="sm dim">Superseded: {answer.supersedes.map((x) => `${x.value} (${x.doc} p.${x.page})`).join(", ")}</div>}
                    </>
                  ) : (
                    <>
                      <div><span className="b bad">not found</span> <b>No answer given.</b></div>
                      <div className="sm dim">{answer.reason}</div>
                      <div className="sm">Routed to the expert review queue{answer.queued ? <> as <span className="mono">{answer.queued}</span></> : null}.</div>
                    </>
                  )}
                  <div className="sm dim" style={{ marginTop: 6 }}>{answer.model.why}</div>
                </div>
              )}
            </div>
          )}

          {tab === "queue" && <QueuePane tenant={tenant} sid={sid} api={api} bundle={bundle} openPage={openPage} />}

          {tab === "memo" && (
            <div>
              <button className="pri" type="button" disabled={busy} onClick={() => run(async () => setMemo(await api<MemoData>("/api/memo", {})))}>Draft IC memo</button>
              {memo && (
                <div style={{ marginTop: 10 }}>
                  <p>{memo.summary}</p>
                  <p className="dim sm">{memo.summary_label.note}. Open items: {memo.open_items}.</p>
                  {memo.sections.map((sec) => (
                    <div key={sec.name}>
                      <h3>{sec.name}</h3>
                      {sec.rows.map((r) => (
                        <div key={r.text} className="sm" style={{ marginBottom: 4 }}>
                          <span className={`b ${r.kind === "fact" ? "ok" : r.kind === "open" ? "bad" : ""}`}>{r.kind}</span> {r.text}
                          {r.cite && r.doc && r.page ? <> <a className="lnk" onClick={() => openPage({ doc: r.doc!, page: r.page! })}>[{r.cite}]</a></> : null}
                        </div>
                      ))}
                    </div>
                  ))}
                  <p className="dim sm">{memo.signoff}</p>
                </div>
              )}
            </div>
          )}

          {tab === "eval" && (
            <div>
              <p className="dim sm" style={{ marginTop: 0 }}>Labelled answer key, scored offline. Recall and false positives are reported per document type, never as one number.</p>
              <div className="chips">
                <button type="button" disabled={busy} onClick={() => loadEval("full")}>Run eval</button>
                <button type="button" disabled={busy} onClick={() => loadEval("no_ocr_repair")}>Break it: no OCR repair</button>
                <button type="button" disabled={busy} onClick={() => loadEval("no_unreadable_check")}>Break it: no unreadable check</button>
              </div>
              {evalRes && <EvalView r={evalRes} />}
            </div>
          )}
        </section>

        <section className="card" aria-label="Document viewer">
          <div className="docs">
            {(bundle?.docs ?? []).map((d) => (
              <button key={d.id} type="button" className={page?.data.doc === d.id ? "on" : ""} onClick={() => openPage({ doc: d.id, page: 1 })}>{d.id} {d.title}</button>
            ))}
          </div>
          {page ? (
            <div className="sm">
              <b>{page.data.title}</b> · page {page.data.page}/{page.data.pages}
              {page.data.scan && <span className="b warn">scanned · rotated {page.data.rotation}° and corrected · {page.data.repaired_chars} characters repaired</span>}
              {Object.keys(page.data.redactions).length > 0 && <span className="b ok">redacted before indexing: {Object.entries(page.data.redactions).map(([k, v]) => `${v} ${k}`).join(", ")}</span>}
              {page.data.pages > 1 && <> · {Array.from({ length: page.data.pages }, (_, i) => <a key={i} className="lnk" style={{ marginRight: 6 }} onClick={() => openPage({ doc: page.data.doc, page: i + 1 })}>p.{i + 1}</a>)}</>}
            </div>
          ) : (
            <div className="sm dim">Open a document, or click a result to see the exact page and span it cites.</div>
          )}
          <pre className="page" aria-label="Page text">
            {hasSpan ? <>{text.slice(0, s)}<mark id="hl">{text.slice(s, e)}</mark>{text.slice(e)}</> : text}
          </pre>
        </section>
      </main>
    </>
  );
}

function Badge({ c }: { c: Claim }) {
  if (c.status === "found") return c.scan ? <span className="b warn">scanned source</span> : <span className="b ok">cited</span>;
  if (c.status === "approved") return <span className="b ok">approved</span>;
  if (c.status === "corrected") return <span className="b ok">reviewer-corrected</span>;
  if (c.status === "confirmed_absent") return <span className="b ok">confirmed absent</span>;
  if (c.status === "review") return <span className="b bad">needs expert</span>;
  return <span className="b bad">not found</span>;
}

function EvalView({ r }: { r: EvalResult }) {
  return (
    <div>
      <div className={`banner ${r.gate.passed ? "pass" : "fail"}`}>{r.gate.passed ? "Regression gate: PASS" : `Regression gate: BLOCKED. ${r.gate.problems.join("; ")}`}</div>
      <table>
        <thead><tr><th>Type</th><th>Terms</th><th>Expected</th><th>Found</th><th>Recall</th><th>Routed</th><th>FP</th><th>FP rate</th></tr></thead>
        <tbody>
          {r.rows.map((x) => (
            <tr key={x.type}><td>{x.type}</td><td>{x.terms}</td><td>{x.expected}</td><td>{x.tp}</td><td>{money(x.recall)}</td><td>{x.routed}</td><td>{x.fp}</td><td>{money(x.fp_rate)}</td></tr>
          ))}
        </tbody>
      </table>
      <p className="sm dim">Variant: {r.variant}. Clean pages recall {money(r.slices.clean.recall)}, scanned pages recall {money(r.slices.scanned.recall)}.</p>
    </div>
  );
}

function QueuePane({ tenant, sid, api, bundle, openPage }: {
  tenant: string;
  sid: string;
  api: <T>(path: string, body?: unknown) => Promise<T>;
  bundle: Bundle | null;
  openPage: (s: Span) => void;
}) {
  const qc = useQueryClient();
  const queue = useQuery({ queryKey: ["queue", tenant, sid], queryFn: () => api<{ items: QueueRow[] }>("/api/queue") });
  const audit = useQuery({ queryKey: ["queue", "audit", tenant, sid], queryFn: () => api<AuditData>("/api/audit") });
  const [err, setErr] = useState("");
  const refresh = () => qc.invalidateQueries({ queryKey: ["queue"] });
  const decide = async (body: object) => {
    setErr("");
    try {
      await api("/api/review", body);
      await refresh();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };
  const docs = useMemo(() => bundle?.docs ?? [], [bundle]);
  return (
    <div>
      <p className="dim sm" style={{ marginTop: 0 }}>Every open term and every question the system would not guess lands here. A correction must cite a page and is written to the audit log.</p>
      {err && <p role="alert" className="nf sm">{err}</p>}
      {queue.data?.items.length === 0 && <p className="dim">Nothing queued yet. Extract the terms or ask a question first.</p>}
      {queue.data?.items.map((it) => (
        <QueueCard key={it.key} it={it} docs={docs} onDecide={decide} openPage={openPage} />
      ))}
      <h3>Audit log <span className={`b ${audit.data?.chain_ok === false ? "bad" : "ok"}`}>{audit.data ? (audit.data.chain_ok ? "hash chain intact" : "CHAIN BROKEN") : ""}</span></h3>
      <div className="sm mono">
        {audit.data?.entries.map((e) => (
          <div key={e.hash}>{new Date(e.ts * 1000).toISOString().slice(11, 19)} {e.actor} {e.action} {e.target} <span className="dim">{e.hash.slice(0, 8)}</span></div>
        ))}
      </div>
    </div>
  );
}

function QueueCard({ it, docs, onDecide, openPage }: { it: QueueRow; docs: DocInfo[]; onDecide: (b: object) => void; openPage: (s: Span) => void }) {
  const open = it.status === "open";
  const [value, setValue] = useState("");
  const [doc, setDoc] = useState(it.hint?.doc ?? docs[0]?.id ?? "");
  const [pg, setPg] = useState(String(it.hint?.page ?? 1));
  const [note, setNote] = useState("");
  return (
    <div className="item" data-k={it.key}>
      <h4>{it.label} <span className={`b ${open ? "bad" : "ok"}`}>{it.status.replace("_", " ")}</span> <span className="b">{it.kind}</span></h4>
      <div className="sm dim">{it.reason}</div>
      {it.status === "corrected" && <div className="sm">Corrected to <b>{it.value}</b> citing {it.doc} p.{it.page}{it.note ? `: ${it.note}` : ""}</div>}
      {it.hint && <div className="sm"><a className="lnk" onClick={() => openPage({ doc: it.hint!.doc, page: it.hint!.page })}>Open {it.hint.doc} p.{it.hint.page}</a></div>}
      {open && (
        <form onSubmit={(ev) => { ev.preventDefault(); onDecide({ key: it.key, action: "correct", value, doc, page: Number(pg), note }); }}>
          <input type="text" aria-label="Corrected value" placeholder="corrected value" value={value} onChange={(ev) => setValue(ev.target.value)} />
          <select aria-label="Cited document" value={doc} onChange={(ev) => setDoc(ev.target.value)}>{docs.map((d) => <option key={d.id} value={d.id}>{d.id} {d.title}</option>)}</select>
          <input type="number" aria-label="Cited page" min={1} style={{ width: 70 }} value={pg} onChange={(ev) => setPg(ev.target.value)} />
          <input type="text" aria-label="Note" placeholder="note" value={note} onChange={(ev) => setNote(ev.target.value)} />
          <button type="submit" className="pri">Correct</button>
          <button type="button" onClick={() => onDecide({ key: it.key, action: "approve" })}>Approve</button>
          <button type="button" onClick={() => onDecide({ key: it.key, action: "confirm_absent" })}>Confirm absent</button>
        </form>
      )}
    </div>
  );
}
