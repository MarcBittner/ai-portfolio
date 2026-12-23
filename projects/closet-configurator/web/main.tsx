import { useCallback, useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { CATALOGS, Design, KINDS, SectionKind } from "../shared/catalog.js";
import { Quote } from "../shared/engine.js";
import type { Dealer, Homeowner, Saved, Store } from "../server/store.js";
import { api } from "./api.js";
import { Viewer } from "./Viewer.js";
import "./style.css";

type SavedRow = Saved & { quote: Quote };
type Release = ReturnType<Store["releaseCheck"]>;
type Owners = { id: string; dealer: Dealer; room: string; homeowner: Homeowner | null }[];
type Run = (fn: () => Promise<unknown>, done?: string) => Promise<void>;

const CANDIDATE = "2026.2";
const money = (n: number) => `$${n.toLocaleString("en-US")}`;
const START: Design = {
  wallWidth: 120, height: 96, depth: 24,
  sections: [{ kind: "double-hang", width: 30 }, { kind: "drawers", width: 24 }, { kind: "shelves", width: 24 }, { kind: "long-hang", width: 30 }],
};

function DesignTab({ dealers, run, version }: { dealers: Dealer[]; run: Run; version: number }) {
  const [dealerId, setDealer] = useState("harbor");
  const [design, setDesign] = useState<Design>(START);
  const [quote, setQuote] = useState<(Quote & { catalog: string }) | null>(null);
  const [saved, setSaved] = useState<SavedRow[]>([]);
  const [homeowner, setHomeowner] = useState("Alex Kim");

  useEffect(() => {
    let stale = false;
    api<Quote & { catalog: string }>("/api/quote", { dealerId, design }).then((q) => { if (!stale) setQuote(q); }).catch(() => setQuote(null));
    return () => { stale = true; };
  }, [dealerId, design, version]);
  useEffect(() => { api<SavedRow[]>(`/api/designs?dealer=${dealerId}`).then(setSaved).catch(() => setSaved([])); }, [dealerId, version]);

  const flagged = useMemo(() => (quote?.problems ?? []).flatMap((p) => (p.section === null ? [] : [p.section])), [quote]);
  const section = (i: number, patch: Partial<Design["sections"][number]>) =>
    setDesign({ ...design, sections: design.sections.map((s, n) => (n === i ? { ...s, ...patch } : s)) });
  const select = (label: string, value: number, options: number[], change: (v: number) => void) => (
    <label>{label}
      <select value={value} onChange={(e) => change(Number(e.target.value))}>
        {options.map((o) => <option key={o} value={o}>{o}"</option>)}
      </select>
    </label>
  );

  return (
    <div className="grid">
      <section className="card">
        <label>Dealer
          <select value={dealerId} onChange={(e) => setDealer(e.target.value)}>
            {dealers.map((d) => <option key={d.id} value={d.id}>{d.name} ({d.region})</option>)}
          </select>
        </label>
        <div className="row">
          {select("Wall width", design.wallWidth, [72, 84, 96, 120, 144, 168], (wallWidth) => setDesign({ ...design, wallWidth }))}
          {select("Height", design.height, [84, 96, 108], (height) => setDesign({ ...design, height }))}
          {select("Depth", design.depth, [14, 16, 24], (depth) => setDesign({ ...design, depth }))}
        </div>
        <h2>Sections, left to right</h2>
        {design.sections.map((s, i) => (
          <div className={`section${flagged.includes(i) ? " bad" : ""}`} key={i}>
            <select aria-label={`Section ${i + 1} type`} value={s.kind} onChange={(e) => section(i, { kind: e.target.value as SectionKind })}>
              {Object.entries(KINDS).map(([k, name]) => <option key={k} value={k}>{name}</option>)}
            </select>
            <select aria-label={`Section ${i + 1} width`} value={s.width} onChange={(e) => section(i, { width: Number(e.target.value) })}>
              {[18, 24, 30, 34, 36].map((w) => <option key={w} value={w}>{w}"</option>)}
            </select>
            <button aria-label={`Remove section ${i + 1}`} onClick={() => setDesign({ ...design, sections: design.sections.filter((_, n) => n !== i) })}>×</button>
          </div>
        ))}
        <button disabled={design.sections.length >= 8} onClick={() => setDesign({ ...design, sections: [...design.sections, { kind: "shelves", width: 24 }] })}>Add section</button>
      </section>
      <section className="card view">
        <Viewer design={design} flagged={flagged} />
        {quote && (
          <div className="quote">
            <div><span className="price">{money(quote.price)}</span> installed estimate, catalog {quote.catalog}</div>
            <div>{quote.usedWidth}" of {design.wallWidth}" wall used · {quote.parts} parts</div>
            {quote.problems.length === 0
              ? <p className="ok">Fits. Every section can be built.</p>
              : <ul className="problems">{quote.problems.map((p) => <li key={p.message}>{p.message}</li>)}</ul>}
          </div>
        )}
        <div className="row save">
          <label>Homeowner<input value={homeowner} maxLength={40} onChange={(e) => setHomeowner(e.target.value)} /></label>
          <button className="primary" disabled={!quote || quote.problems.length > 0}
            onClick={() => run(() => api("/api/designs", { dealerId, design, homeowner, room: "New closet" }), "Design saved.")}>Save design</button>
        </div>
      </section>
      <section className="card wide">
        <h2>Saved designs for this dealer</h2>
        <div className="scroll"><table>
          <thead><tr><th>Design</th><th>Room</th><th>Homeowner</th><th>Wall</th><th>Price</th><th></th></tr></thead>
          <tbody>{saved.map((s) => (
            <tr key={s.id}>
              <td>{s.id}{s.pinned && <span className="tag">pinned {s.pinned}</span>}</td><td>{s.room}</td>
              <td>{s.homeowner?.name ?? "erased"}</td><td>{s.design.wallWidth}"</td><td>{money(s.quote.price)}</td>
              <td><button onClick={() => { setDesign(s.design); window.scrollTo({ top: 0, behavior: "smooth" }); }}>Open in 3D</button></td>
            </tr>
          ))}</tbody>
        </table></div>
      </section>
    </div>
  );
}

function ReleaseTab({ run, version }: { run: Run; version: number }) {
  const [report, setReport] = useState<Release | null>(null);
  useEffect(() => { api<Release>(`/api/release?candidate=${CANDIDATE}`).then(setReport).catch(() => setReport(null)); }, [version]);
  if (!report) return <p className="pad">Running the check…</p>;
  return (
    <div>
      <p className="lead">Catalog <b>{CATALOGS[CANDIDATE].label}</b> is waiting to ship. Every saved design is replayed against it first, so a homeowner's approved closet cannot silently stop being buildable.</p>
      {report.map(({ dealer, rows, blocked, published }) => (
        <section className="card" key={dealer.id} data-dealer={dealer.id}>
          <div className="head">
            <h2>{dealer.name} <small>{dealer.region} · live on {dealer.live}</small></h2>
            <span className={`badge ${published ? "live" : blocked ? "no" : "yes"}`}>{published ? "Published" : blocked ? `${blocked} would break` : "Safe to publish"}</span>
            <button className="primary" disabled={published || blocked > 0}
              onClick={() => run(() => api("/api/release/publish", { dealerId: dealer.id, candidate: CANDIDATE }), `Catalog ${CANDIDATE} is live for ${dealer.name}.`)}>Publish to {dealer.name}</button>
          </div>
          <div className="scroll"><table>
            <thead><tr><th>Design</th><th>Price now</th><th>Price after</th><th>Result</th></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.id} className={r.breaks.length ? "bad" : ""}>
                <td>{r.id}<br /><small>{r.room}</small></td>
                <td>{money(r.before)}</td>
                <td>{money(r.after)}{r.after !== r.before && <small> ({r.after > r.before ? "+" : "−"}{money(Math.abs(r.after - r.before))})</small>}</td>
                <td>{r.pinned ? <span className="tag">stays on {r.pinned}</span> : r.breaks.length === 0 ? "Still builds" : (
                  <>
                    {r.breaks.map((b) => <div key={b}>{b}</div>)}
                    <button onClick={() => run(() => api("/api/release/pin", { dealerId: dealer.id, id: r.id }), `${r.id} stays on its current catalog.`)}>Pin to {dealer.live}</button>
                  </>
                )}</td>
              </tr>
            ))}</tbody>
          </table></div>
        </section>
      ))}
    </div>
  );
}

function PrivacyTab({ run, version, audit }: { run: Run; version: number; audit: string[] }) {
  const [owners, setOwners] = useState<Owners>([]);
  const [exported, setExported] = useState("");
  useEffect(() => { api<Owners>("/api/homeowners").then(setOwners).catch(() => setOwners([])); setExported(""); }, [version]);
  return (
    <div>
      <p className="lead">A homeowner can ask for a copy of their data or for it to be deleted (CCPA, GDPR). Deleting removes the person and keeps the dealer's design and price.</p>
      <section className="card">
        <div className="scroll"><table>
          <thead><tr><th>Design</th><th>Dealer</th><th>Homeowner</th><th>Requests</th></tr></thead>
          <tbody>{owners.map((o) => (
            <tr key={o.id}>
              <td>{o.id}<br /><small>{o.room}</small></td><td>{o.dealer.name}<br /><small>{o.dealer.region}</small></td>
              <td>{o.homeowner ? <>{o.homeowner.name}<br /><small>{o.homeowner.email}<br />{o.homeowner.address}</small></> : <span className="tag">erased</span>}</td>
              <td className="actions">
                <button onClick={() => api(`/api/export?dealer=${o.dealer.id}&id=${o.id}`).then((d) => setExported(JSON.stringify(d, null, 2)))}>Export data</button>
                <button disabled={!o.homeowner} onClick={() => run(() => api("/api/erase", { dealerId: o.dealer.id, id: o.id }), `Personal data for ${o.id} erased.`)}>Erase personal data</button>
              </td>
            </tr>
          ))}</tbody>
        </table></div>
      </section>
      {exported && <section className="card"><h2>Export</h2><pre>{exported}</pre></section>}
      <section className="card">
        <h2>Audit log</h2>
        {audit.length === 0 ? <p>No changes yet.</p> : <ul className="audit">{audit.map((a, i) => <li key={i}>{a}</li>)}</ul>}
      </section>
    </div>
  );
}

const TABS = ["Design", "Release check", "Privacy"] as const;

function App() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Design");
  const [state, setState] = useState<{ dealers: Dealer[]; audit: string[] }>({ dealers: [], audit: [] });
  const [version, setVersion] = useState(0);
  const [note, setNote] = useState("");
  useEffect(() => { api<typeof state>("/api/state").then(setState).catch((e) => setNote(e.message)); }, [version]);
  const run: Run = useCallback(async (fn, done) => {
    try { await fn(); setNote(done ?? ""); } catch (e) { setNote((e as Error).message); }
    setVersion((v) => v + 1);
  }, []);
  return (
    <main>
      <header>
        <div>
          <h1>Closet design studio</h1>
          <p>A 3D configurator that home-organization dealers can trust: design in the home, price it, and ship catalog updates without breaking saved designs. All data is invented.</p>
        </div>
        <button onClick={() => run(() => api("/api/reset", {}), "Sample data reset.")}>Reset sample data</button>
      </header>
      <nav>{TABS.map((t) => <button key={t} aria-pressed={tab === t} onClick={() => { setTab(t); setNote(""); }}>{t}</button>)}</nav>
      {note && <p className="note" role="status">{note}</p>}
      <div hidden={tab !== "Design"}><DesignTab dealers={state.dealers} run={run} version={version} /></div>
      {tab === "Release check" && <ReleaseTab run={run} version={version} />}
      {tab === "Privacy" && <PrivacyTab run={run} version={version} audit={state.audit} />}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
