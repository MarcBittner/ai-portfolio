import { useEffect, useState } from "react";
import type { Found, Meta, Physician, Review } from "./types";
import { searchQuery, tone, type Filters } from "./view";

async function get<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status} ${url}`);
  return res.json();
}

export function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [tab, setTab] = useState<"review" | "search">("review");
  const [error, setError] = useState("");

  useEffect(() => {
    get<Meta>("/api/meta").then(setMeta).catch((e) => setError(String(e)));
  }, []);

  return (
    <main>
      <h1>Physician search: ColdFusion to SQL Server and React</h1>
      <p className="lede">
        Four drafts of the new stored procedure, with the faults a coding agent makes. The gate runs each beside the old
        ColdFusion page: no do-not-contact physician shown, none silently lost, no SQL built from input. Invented data.
      </p>
      <nav>
        <button className={tab === "review" ? "on" : ""} onClick={() => setTab("review")}>Review drafts</button>
        <button className={tab === "search" ? "on" : ""} onClick={() => setTab("search")}>Physician search</button>
      </nav>
      {error && <p className="bad" role="alert">{error}</p>}
      {meta && (tab === "review" ? <Reviews meta={meta} /> : <Search meta={meta} />)}
    </main>
  );
}

function Reviews({ meta }: { meta: Meta }) {
  const [draft, setDraft] = useState("draft1");
  const [signed, setSigned] = useState(false);
  const [review, setReview] = useState<Review | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let live = true;
    get<Review>(`/api/review/${draft}?signed_off=${signed}`).then((r) => live && setReview(r));
    return () => { live = false; };
  }, [draft, signed]);

  const pick = (id: string) => { setDraft(id); setSigned(false); setCopied(false); };

  return (
    <>
      <div className="drafts">
        {meta.drafts.map((d) => {
          const status = d.id === draft && review?.draft === draft ? review.status : d.status;
          return (
            <button key={d.id} className={`card ${d.id === draft ? "on" : ""}`} onClick={() => pick(d.id)}>
              <span>{d.id}.sql</span>
              <strong>{d.title}</strong>
              <em className={tone(status)}>{status}</em>
            </button>
          );
        })}
      </div>
      {review && (
        <section>
          <h2>{review.draft}.sql: <span className={tone(review.status)}>{review.status}</span></h2>
          {review.findings.map((f) => (
            <div key={f.rule} className="finding">
              <b>{f.rule} {review.rules[f.rule]}</b>
              <p>{f.text}</p>
            </div>
          ))}
          {review.status === "Needs sign-off" && (
            <div className="finding ask">
              <b>No rule is broken. A person has to agree to the differences.</b>
              <p>{review.intended} physicians on the old page are left out because they asked not to be contacted.</p>
              <button className="primary" onClick={() => setSigned(true)}>Sign off these differences</button>
            </div>
          )}
          <h3>Saved recruiter searches, old page against this draft</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Search</th><th>Old</th><th>New</th><th>Differences</th></tr></thead>
              <tbody>
                {review.searches.map((s) => (
                  <tr key={s.name}>
                    <td>{s.name}</td><td>{s.old}</td><td>{s.new}</td>
                    <td>
                      {s.differences.length === 0 ? "none" : (
                        <details>
                          <summary>{s.differences.length} to read</summary>
                          {s.differences.map((d) => (
                            <p key={d.id}><b>{d.name}</b> ({d.side}, {d.rule}): {d.why}</p>
                          ))}
                        </details>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>Note back to the agent</h3>
          <pre className="wrap">{review.note}</pre>
          <button onClick={() => navigator.clipboard?.writeText(review.note).then(() => setCopied(true), () => setCopied(false))}>
            {copied ? "Copied" : "Copy note"}
          </button>
          <details><summary>Read the T-SQL ({review.draft}.sql)</summary><pre>{review.procedure}</pre></details>
          <details><summary>Read the old ColdFusion page</summary><pre>{meta.legacy}</pre></details>
        </section>
      )}
    </>
  );
}

function Search({ meta }: { meta: Meta }) {
  const [f, setF] = useState<Filters>({ specialty: "Family Medicine", state: "MO", availableBy: "2027", sponsorVisa: false });
  const [found, setFound] = useState<Found | null>(null);

  useEffect(() => {
    let live = true;
    get<Found>(`/api/search?${searchQuery(f)}`).then((r) => live && setFound(r));
    return () => { live = false; };
  }, [f]);

  return (
    <section>
      <form onSubmit={(e) => e.preventDefault()}>
        <label>Specialty
          <select value={f.specialty} onChange={(e) => setF({ ...f, specialty: e.target.value })}>
            <option value="">Any</option>{meta.specialties.map((s) => <option key={s}>{s}</option>)}
          </select>
        </label>
        <label>State
          <select value={f.state} onChange={(e) => setF({ ...f, state: e.target.value })}>
            <option value="">Any</option>{meta.states.map((s) => <option key={s}>{s}</option>)}
          </select>
        </label>
        <label>Available by
          <select value={f.availableBy} onChange={(e) => setF({ ...f, availableBy: e.target.value })}>
            <option value="">Any year</option>{["2027", "2028", "2029"].map((y) => <option key={y}>{y}</option>)}
          </select>
        </label>
        <label className="check">
          <input type="checkbox" checked={f.sponsorVisa} onChange={(e) => setF({ ...f, sponsorVisa: e.target.checked })} />
          Employer sponsors visas
        </label>
      </form>
      {found && (
        <>
          <p><b>{found.rows.length} physicians</b> from draft4.sql. The old page returns {found.old_count}.</p>
          <People rows={found.rows} />
          {found.withheld.length > 0 && (
            <>
              <h3 className="bad">{found.withheld.length} the old page would have shown: do not contact</h3>
              <People rows={found.withheld} />
            </>
          )}
        </>
      )}
    </section>
  );
}

function People({ rows }: { rows: Physician[] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr><th>Physician</th><th>Specialty</th><th>Stage</th><th>Finishes</th><th>Home</th>
            {rows[0]?.reason && <th>Do not contact since</th>}</tr>
        </thead>
        <tbody>
          {rows.map((p) => (
            <tr key={p.id}>
              <td>{p.first_name} {p.last_name}, {p.degree}</td><td>{p.specialty}</td>
              <td>{p.stage}</td><td>{p.finish_year ?? "now"}</td><td>{p.home_state}</td>
              {rows[0]?.reason && <td>{p.reason}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
