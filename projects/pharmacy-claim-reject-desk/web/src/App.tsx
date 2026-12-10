import { Fragment, useCallback, useEffect, useState } from "react";
import { call, Claim, EvalReport, Pharmacy } from "./api";
import { ClaimPanel } from "./ClaimPanel";

const README = "https://github.com/MarcBittner/ai-portfolio/tree/main/projects/pharmacy-claim-reject-desk#technical-details";

const GROUPS: [string, (c: Claim) => boolean][] = [
  ["Overdue refills", (c) => c.reject_code === "ADH"],
  ["Rejected claims", (c) => c.reject_code !== "ADH"],
];

export function App() {
  const [pharmacies, setPharmacies] = useState<Pharmacy[]>([]);
  const [pharmacy, setPharmacy] = useState("elm-street");
  const [claims, setClaims] = useState<Claim[]>([]);
  const [selected, setSelected] = useState("");
  const [report, setReport] = useState<EvalReport | null>(null);
  const [round, setRound] = useState(0);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setClaims((await call<{ claims: Claim[] }>("/api/claims", pharmacy)).claims);
    } catch (e) {
      setError(String(e));
    }
  }, [pharmacy]);

  useEffect(() => {
    call<{ pharmacies: Pharmacy[] }>("/api/pharmacies", "").then((d) => setPharmacies(d.pharmacies));
    call<EvalReport>("/api/eval", "").then(setReport);
  }, []);
  useEffect(() => {
    load();
  }, [load]);

  const current = claims.find((c) => c.ref === selected) ?? claims[0];

  return (
    <main>
      <header>
        <h1>Pharmacy follow-up desk</h1>
        <p>
          Patients overdue for a refill, and prescriptions the insurer rejected. Code picks the next step, a model writes
          the message, a checker blocks unsafe wording, and nothing is sent until a pharmacist approves. All data is
          invented.
        </p>
        <div className="buttons">
          <label>
            Pharmacy{" "}
            <select
              value={pharmacy}
              onChange={(e) => {
                setClaims([]);
                setSelected("");
                setPharmacy(e.target.value);
              }}
            >
              {pharmacies.map((p) => (
                <option key={p.slug} value={p.slug}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <button
            onClick={async () => {
              await call("/api/reset", pharmacy, {});
              await load();
              setRound((r) => r + 1);
            }}
          >
            Reset sample data
          </button>
        </div>
      </header>
      {error && <p className="blocked">{error}</p>}
      <div className="columns">
        <nav aria-label="rejected claims">
          {GROUPS.map(([title, match]) => {
            const rows = claims.filter(match);
            if (!rows.length) return null;
            return (
              <Fragment key={title}>
                <h3>{title}</h3>
                {rows.map((c) => (
                  <button
                    key={c.ref}
                    className={c.ref === current?.ref ? "row active" : "row"}
                    onClick={() => setSelected(c.ref)}
                  >
                    <span>
                      <b>{c.ref}</b> {c.patient}
                    </span>
                    <span className="muted">
                      {c.reject_code === "ADH" ? c.drug : `${c.reject_code} ${c.reject_text}`}
                    </span>
                    <span className={`status ${c.status}`}>{c.status}</span>
                  </button>
                ))}
              </Fragment>
            );
          })}
        </nav>
        {current && <ClaimPanel key={`${pharmacy}-${current.ref}-${round}`} claim={current} pharmacy={pharmacy} onChange={load} />}
      </div>
      {report && (
        <details className="panel">
          <summary>
            Regression checks: {report.gate === "pass" ? "all passing" : "FAILING"} (
            {report.groups.map((g) => `${g.group} ${g.passed}/${g.total}`).join(" · ")})
          </summary>
          <p className="muted">These test the rules and the message checker on hand-labelled cases, not the model.</p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Case</th>
                  <th>Expected</th>
                  <th>Got</th>
                </tr>
              </thead>
              <tbody>
                {report.rows.map((r) => (
                  <tr key={r.group + r.case} className={r.ok ? "" : "blocked"}>
                    <td>{r.case}</td>
                    <td>{r.want}</td>
                    <td>{r.got}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
      <footer>
        <a href={README}>Technical details</a>
      </footer>
    </main>
  );
}
