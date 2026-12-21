import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Partner = { id: number; name: string; apiKey: string };
type Listing = {
  id: number; propertyId: number; propertyName: string; unitNo: string; beds: number; baths: number; sqft: number;
  rentCents: number; availableOn: string; headline: string; description: string; status: string; version: number; updatedAt: string;
};
type Property = { id: number; name: string; city: string; state: string; counts: Record<string, number> };
type FieldError = { field: string; message: string };
type Ev = { at: string; actor: string; action: string; detail: string };
type Page = { items: Listing[]; total: number; page: number; size: number };
type RowResult = { row: number; ok: boolean; listingId: number | null; errors: FieldError[] };
type ImportResult = { created: number; rejected: number; rows: RowResult[]; replayed: boolean };
type Finding = { rule: string; line: number; message: string };
type Case = { id: string; title: string; prompt: string; diff: string };
type Review = { caseId: string; findings: Finding[]; verdict: string; summary: string | null; summaryTier: string };
type Decision = { title: string; why: string };

class ApiFail extends Error {
  constructor(public status: number, msg: string, public errors: FieldError[]) { super(msg); }
}

async function call<T>(key: string | null, method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
  const h: Record<string, string> = { ...headers };
  if (key) h["X-Api-Key"] = key;
  if (body !== undefined && !h["content-type"]) h["content-type"] = "application/json";
  const res = await fetch(path, { method, headers: h, body: body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body) });
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) throw new ApiFail(res.status, data?.error ?? res.statusText, data?.errors ?? []);
  return data as T;
}

const dollars = (c: number) => "$" + (c / 100).toLocaleString("en-US", { maximumFractionDigits: 0 });
const blank = (propertyId: number) => ({ propertyId, unitNo: "", beds: 1, baths: 1, sqft: 600, rentCents: 190000, availableOn: new Date(Date.now() + 14 * 864e5).toISOString().slice(0, 10), headline: "", description: "" });

function Listings({ partner }: { partner: Partner }) {
  const k = partner.apiKey;
  const [props, setProps] = useState<Property[]>([]);
  const [page, setPage] = useState<Page | null>(null);
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [pg, setPg] = useState(0);
  const [sel, setSel] = useState<Listing | null>(null);
  const [form, setForm] = useState<ReturnType<typeof blank> | null>(null);
  const [events, setEvents] = useState<Ev[]>([]);
  const [errs, setErrs] = useState<FieldError[]>([]);
  const [msg, setMsg] = useState("");

  const load = useCallback(async () => {
    const qs = new URLSearchParams({ page: String(pg), size: "6" });
    if (status) qs.set("status", status);
    if (q) qs.set("q", q);
    const [p, l] = await Promise.all([call<Property[]>(k, "GET", "/api/properties"), call<Page>(k, "GET", "/api/listings?" + qs)]);
    setProps(p); setPage(l);
  }, [k, status, q, pg]);
  useEffect(() => { load().catch((e) => setMsg(String(e.message))); }, [load]);
  useEffect(() => { setSel(null); setForm(null); setPg(0); }, [k]);

  const open = async (l: Listing) => {
    setErrs([]); setMsg(""); setSel(l);
    setForm({ ...l });
    setEvents(await call<Ev[]>(k, "GET", `/api/listings/${l.id}/events`));
  };
  const fail = (e: unknown) => {
    if (e instanceof ApiFail) { setErrs(e.errors); setMsg(`${e.status}: ${e.message}`); } else setMsg(String(e));
  };
  const refreshSel = async (id: number) => {
    const l = await call<Listing>(k, "GET", `/api/listings/${id}`);
    setSel(l); setForm({ ...l });
    setEvents(await call<Ev[]>(k, "GET", `/api/listings/${id}/events`));
    await load();
  };
  const save = async () => {
    if (!form) return;
    setErrs([]); setMsg("");
    try {
      if (sel) { await call<Listing>(k, "PUT", `/api/listings/${sel.id}`, form, { "If-Match": String(sel.version) }); await refreshSel(sel.id); setMsg("Saved."); }
      else { const l = await call<Listing>(k, "POST", "/api/listings", form); await load(); await open(l); setMsg("Created as a draft."); }
    } catch (e) { fail(e); }
  };
  const act = async (action: string) => {
    if (!sel) return;
    setErrs([]); setMsg("");
    try { await call<Listing>(k, "POST", `/api/listings/${sel.id}/${action}`, undefined, { "If-Match": String(sel.version) }); await refreshSel(sel.id); setMsg(`Done: ${action}.`); }
    catch (e) { fail(e); }
  };
  const upd = (f: string, v: string | number) => setForm((o) => (o ? { ...o, [f]: v } : o));
  const bad = (f: string) => errs.some((e) => e.field === f);
  const can: Record<string, string[]> = { DRAFT: ["publish"], PAUSED: ["publish", "rent"], PUBLISHED: ["pause", "rent"], RENTED: ["reopen"] };

  return (
    <>
      <div className="card">
        <b>Try this (about three minutes)</b>
        <ol className="try">
          <li>Open <i>Studio</i> (unit 201, a draft) and press <b>Publish</b>: the service refuses and names the fields a renter needs.</li>
          <li>Set the headline to "Bright studio near the waterfront", save, then publish again. The history on the right records each step.</li>
          <li>Switch partner above: the other manager sees none of these rows, and cannot open them by id.</li>
          <li>Then try the <b>Bulk import</b> tab, then <b>AI change review</b>.</li>
        </ol>
      </div>
      <div className="card">
        <div className="row">
          {props.map((p) => <span key={p.id} className="note"><b>{p.name}</b> ({p.city}, {p.state}): {Object.entries(p.counts).map(([s, n]) => `${n} ${s.toLowerCase()}`).join(", ") || "no units"}</span>)}
        </div>
        <div className="row">
          <select value={status} onChange={(e) => { setStatus(e.target.value); setPg(0); }} aria-label="status filter">
            <option value="">All statuses</option>{["DRAFT", "PUBLISHED", "PAUSED", "RENTED"].map((s) => <option key={s}>{s}</option>)}
          </select>
          <input placeholder="Search headline, unit or building" value={q} onChange={(e) => { setQ(e.target.value); setPg(0); }} />
          <button className="p" onClick={() => { setSel(null); setErrs([]); setMsg(""); setEvents([]); setForm(blank(props[0]?.id ?? 0)); }}>New listing</button>
        </div>
        <table>
          <thead><tr><th>Building</th><th>Unit</th><th>Headline</th><th>Rent</th><th>Beds</th><th>Status</th></tr></thead>
          <tbody>
            {page?.items.map((l) => (
              <tr key={l.id} className={sel?.id === l.id ? "sel" : ""} onClick={() => open(l)}>
                <td>{l.propertyName}</td><td>{l.unitNo}</td><td>{l.headline || <i className="note">(no headline)</i>}</td>
                <td>{dollars(l.rentCents)}</td><td>{l.beds === 0 ? "Studio" : l.beds}</td><td><span className={"tag " + l.status}>{l.status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="row" style={{ marginTop: 10 }}>
          <button className="s" disabled={pg === 0} onClick={() => setPg(pg - 1)}>Previous</button>
          <span className="note">{page ? `${page.total} listings, page ${page.page + 1} of ${Math.max(1, Math.ceil(page.total / page.size))}` : ""}</span>
          <button className="s" disabled={!page || (pg + 1) * page.size >= page.total} onClick={() => setPg(pg + 1)}>Next</button>
        </div>
      </div>
      {form && (
        <div className="card">
          <div className="row"><b>{sel ? `Unit ${sel.unitNo} at ${sel.propertyName}` : "New listing"}</b>
            {sel && <span className={"tag " + sel.status}>{sel.status}</span>}{sel && <span className="note">version {sel.version}</span>}</div>
          <div className="grid">
            {!sel && <label>Building<select value={form.propertyId} onChange={(e) => upd("propertyId", Number(e.target.value))}>{props.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>}
            <label className={bad("unitNo") ? "bad" : ""}>Unit<input value={form.unitNo} onChange={(e) => upd("unitNo", e.target.value)} /></label>
            <label className={bad("beds") ? "bad" : ""}>Bedrooms<input type="number" value={form.beds} onChange={(e) => upd("beds", Number(e.target.value))} /></label>
            <label className={bad("baths") ? "bad" : ""}>Bathrooms<input type="number" step="0.5" value={form.baths} onChange={(e) => upd("baths", Number(e.target.value))} /></label>
            <label className={bad("sqft") ? "bad" : ""}>Square feet<input type="number" value={form.sqft} onChange={(e) => upd("sqft", Number(e.target.value))} /></label>
            <label className={bad("rentCents") ? "bad" : ""}>Monthly rent ($)<input type="number" value={form.rentCents / 100} onChange={(e) => upd("rentCents", Math.round(Number(e.target.value) * 100))} /></label>
            <label className={bad("availableOn") ? "bad" : ""}>Move-in date<input type="date" value={form.availableOn} onChange={(e) => upd("availableOn", e.target.value)} /></label>
          </div>
          <label className={bad("headline") ? "bad" : ""} style={{ marginTop: 8 }}>Headline<input value={form.headline} onChange={(e) => upd("headline", e.target.value)} /></label>
          <label className={bad("description") ? "bad" : ""} style={{ marginTop: 8 }}>Description<textarea value={form.description} onChange={(e) => upd("description", e.target.value)} /></label>
          {errs.length > 0 && <ul className="err">{errs.map((e, i) => <li key={i}><b>{e.field}</b>: {e.message}</li>)}</ul>}
          {msg && <p className={errs.length || /^\d{3}/.test(msg) ? "err" : "note"} role="status">{msg}</p>}
          <div className="row">
            <button className="p" onClick={save}>{sel ? "Save changes" : "Create draft"}</button>
            {sel && (can[sel.status] ?? []).map((a) => <button key={a} className="s" onClick={() => act(a)}>{a[0].toUpperCase() + a.slice(1)}</button>)}
          </div>
          {sel && (
            <>
              <b>History</b>
              <table><tbody>{events.map((e, i) => <tr key={i}><td>{e.at.slice(0, 19).replace("T", " ")}</td><td>{e.actor}</td><td>{e.action}</td><td>{e.detail}</td></tr>)}</tbody></table>
            </>
          )}
        </div>
      )}
      {!form && msg && <p className="err">{msg}</p>}
    </>
  );
}

function Importer({ partner }: { partner: Partner }) {
  const [props, setProps] = useState<Property[]>([]);
  const [csv, setCsv] = useState("");
  const [key, setKey] = useState("upload-1");
  const [res, setRes] = useState<ImportResult | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    call<Property[]>(partner.apiKey, "GET", "/api/properties").then((p) => {
      setProps(p);
      const id = p[0]?.id ?? 0;
      setCsv(`property_id,unit_no,beds,baths,sqft,rent,available_on,headline\n${id},501,1,1,640,1925,${new Date(Date.now() + 20 * 864e5).toISOString().slice(0, 10)},Sunny one-bedroom with city view\n${id},101,2,1,800,2300,2027-03-01,Existing unit number\n${id},502,two,1,800,2300,2027-03-01,Bad bedroom count`);
    });
    setRes(null);
  }, [partner.apiKey]);
  const run = async () => {
    setErr("");
    try { setRes(await call<ImportResult>(partner.apiKey, "POST", "/api/listings/import", csv, { "Idempotency-Key": key, "content-type": "text/csv" })); }
    catch (e) { setErr(e instanceof ApiFail ? `${e.status}: ${e.message} ${e.errors.map((x) => x.message).join("; ")}` : String(e)); }
  };
  return (
    <div className="card">
      <p><b>Bulk import.</b> A partner uploads a spreadsheet of units for {props[0]?.name ?? "a building"}. Each bad row is rejected on its own with the reason; good rows are created as drafts.
        Press Import twice with the same key: the second answer is a replay and creates nothing. Change the key to import again.</p>
      <div className="row"><label>Idempotency key<input value={key} onChange={(e) => setKey(e.target.value)} /></label></div>
      <textarea style={{ minHeight: 140, fontFamily: "monospace" }} value={csv} onChange={(e) => setCsv(e.target.value)} aria-label="csv" />
      <div className="row" style={{ marginTop: 8 }}><button className="p" onClick={run}>Import</button></div>
      {err && <p className="err">{err}</p>}
      {res && (
        <div role="status">
          <p><b>{res.created} created, {res.rejected} rejected</b>{res.replayed && <span className="tag PAUSED" style={{ marginLeft: 8 }}>replay: nothing created again</span>}</p>
          <table><tbody>{res.rows.map((r) => <tr key={r.row}><td>row {r.row}</td><td>{r.ok ? `created listing ${r.listingId}` : <span className="err">{r.errors.map((e) => e.message).join("; ")}</span>}</td></tr>)}</tbody></table>
        </div>
      )}
    </div>
  );
}

function ReviewDesk() {
  const [cases, setCases] = useState<Case[]>([]);
  const [out, setOut] = useState<Record<string, Review>>({});
  const [busy, setBusy] = useState("");
  useEffect(() => { call<Case[]>(null, "GET", "/api/review/cases").then(setCases); }, []);
  const run = async (id: string) => {
    setBusy(id);
    try { const r = await call<Review>(null, "POST", "/api/review", { caseId: id }); setOut((o) => ({ ...o, [id]: r })); } finally { setBusy(""); }
  };
  return (
    <>
      <div className="card">
        <p><b>AI-assisted change, with a review gate.</b> Below, a model-written change for the next feature (raise rents across a building) and the version after the review comments.
          The review checks are plain code, so they always run and always give the same findings. A model then writes a two-sentence note for the author, labelled with the tier that answered; if no model answers, the page says so and the findings stand alone.</p>
      </div>
      {cases.map((c) => (
        <div className="card" key={c.id}>
          <div className="row"><b>{c.title}</b><span className="note">Request: {c.prompt}</span></div>
          <pre>{c.diff.split("\n").map((l, i) => <div key={i} className={l.startsWith("+") && !l.startsWith("+++") ? "add" : ""}>{l}</div>)}</pre>
          <button className="p" disabled={busy === c.id} onClick={() => run(c.id)}>{busy === c.id ? "Reviewing..." : "Run review"}</button>
          {out[c.id] && (
            <div role="status" style={{ marginTop: 10 }}>
              <p><b>Verdict: {out[c.id].verdict}</b></p>
              {out[c.id].findings.length === 0 && <div className="pass">Tenant scope, version check, bound parameters, no read in a loop, test included.</div>}
              {out[c.id].findings.map((f, i) => <div className="find" key={i}><b>{f.rule}</b>{f.line ? ` (diff line ${f.line})` : ""}: {f.message}</div>)}
              <p className="note">Model note ({out[c.id].summaryTier}): {out[c.id].summary ?? "no model answered; fixed-rule findings above are the whole review"}</p>
            </div>
          )}
        </div>
      ))}
    </>
  );
}

function Design() {
  const [d, setD] = useState<Decision[]>([]);
  useEffect(() => { call<Decision[]>(null, "GET", "/api/decisions").then(setD); }, []);
  return <div className="card">{d.map((x) => <p key={x.title}><b>{x.title}.</b> {x.why}</p>)}</div>;
}

function App() {
  const [partners, setPartners] = useState<Partner[]>([]);
  const [pid, setPid] = useState(0);
  const [tab, setTab] = useState("listings");
  useEffect(() => { call<Partner[]>(null, "GET", "/api/partners").then((p) => { setPartners(p); setPid(p[0]?.id ?? 0); }); }, []);
  const partner = partners.find((p) => p.id === pid);
  const tabs: [string, string][] = [["listings", "Listings"], ["import", "Bulk import"], ["review", "AI change review"], ["design", "Design choices"]];
  return (
    <>
      <header>
        <h1>Rental listing manager</h1>
        <label style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>Signed in as
          <select value={pid} onChange={(e) => setPid(Number(e.target.value))}>{partners.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <nav>{tabs.map(([id, label]) => <button key={id} className={tab === id ? "on" : ""} onClick={() => setTab(id)}>{label}</button>)}</nav>
        <p className="lead">A REST service and a React screen for property partners to list and manage rental units end to end: validated drafts, a publish gate, edit conflicts caught by version, a history per listing, and bulk upload that is safe to retry. All names and rents are made up.</p>
      </header>
      <main>
        {tab === "listings" && partner && <Listings partner={partner} />}
        {tab === "import" && partner && <Importer partner={partner} />}
        {tab === "review" && <ReviewDesk />}
        {tab === "design" && <Design />}
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
