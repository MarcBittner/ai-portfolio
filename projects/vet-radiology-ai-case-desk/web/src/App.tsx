import { Fragment, useCallback, useEffect, useState } from "react";
import { call, Study, EvalReport, Practice } from "./api";
import { StudyPanel } from "./StudyPanel";

const README = "https://github.com/MarcBittner/ai-portfolio/tree/main/projects/vet-radiology-ai-case-desk#technical-details";

const GROUPS: [string, (c: Study) => boolean][] = [
  ["Waiting on the desk", (c) => c.status === "open"],
  ["Actioned", (c) => c.status !== "open"],
];

export function App() {
  const [practices, setPractices] = useState<Practice[]>([]);
  const [practice, setPractice] = useState("lakeside");
  const [studies, setStudies] = useState<Study[]>([]);
  const [selected, setSelected] = useState("");
  const [report, setReport] = useState<EvalReport | null>(null);
  const [round, setRound] = useState(0);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setStudies((await call<{ studies: Study[] }>("/api/studies", practice)).studies);
    } catch (e) {
      setError(String(e));
    }
  }, [practice]);

  useEffect(() => {
    call<{ practices: Practice[] }>("/api/practices", "").then((d) => setPractices(d.practices));
    call<EvalReport>("/api/eval", "").then(setReport);
  }, []);
  useEffect(() => {
    load();
  }, [load]);

  const current = studies.find((c) => c.ref === selected) ?? studies[0];

  return (
    <main>
      <header>
        <h1>Vet radiology desk: AI reads a clinician can trust</h1>
        <p>
          X-ray studies arrive with an AI preliminary read. Code decides who sees it and how: page the radiologist now,
          show it labelled preliminary, hold it back, or ask for better images. A model words the message, a checker
          blocks overconfident wording, and nothing goes out until a clinician approves. All data is invented.
        </p>
        <div className="buttons">
          <label>
            Practice{" "}
            <select
              value={practice}
              onChange={(e) => {
                setStudies([]);
                setSelected("");
                setPractice(e.target.value);
              }}
            >
              {practices.map((p) => (
                <option key={p.slug} value={p.slug}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <button
            onClick={async () => {
              await call("/api/reset", practice, {});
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
        <nav aria-label="studies">
          {GROUPS.map(([title, match]) => {
            const rows = studies.filter(match);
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
                      {c.study} · {c.flag_text}
                    </span>
                    <span className={`status ${c.status}`}>{c.status}</span>
                  </button>
                ))}
              </Fragment>
            );
          })}
        </nav>
        {current && <StudyPanel key={`${practice}-${current.ref}-${round}`} study={current} practice={practice} onChange={load} />}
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
