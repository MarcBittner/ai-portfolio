import { useEffect, useState } from "react";
import { tracedFetch } from "./trace";

export interface Report {
  builtAt: string;
  node: string;
  stages: { name: string; cmd: string; ok: boolean; seconds: number; tail: string }[];
  bundle: { file: string; lazy: boolean; kb: number; gzipKb: number }[];
  budget: { limitKbGzip: number; totalGzipKb: number; ok: boolean };
}

export function Pipeline() {
  const [report, setReport] = useState<Report | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    tracedFetch("fetch:/api/build-report", "/api/build-report")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(setReport)
      .catch((e) => setErr(String(e)));
  }, []);

  if (err)
    return (
      <p role="alert">
        The build report is not available here: {err}. Run `npm run ci` to create one.
      </p>
    );
  if (!report) return <p>Loading the build report…</p>;
  return (
    <div>
      <p className="note">
        This is the report from the build that produced this very page: the Docker image only exists
        if every stage below passed. Built {report.builtAt} on Node {report.node}.
      </p>
      <section aria-labelledby="h-stages">
        <h2 id="h-stages">Pipeline stages</h2>
        <table>
          <caption className="note">
            Stages run in order; the first failure stops the build.
          </caption>
          <thead>
            <tr>
              <th scope="col">Stage</th>
              <th scope="col">Command</th>
              <th scope="col">Result</th>
              <th scope="col">Seconds</th>
              <th scope="col">Last output</th>
            </tr>
          </thead>
          <tbody>
            {report.stages.map((s) => (
              <tr key={s.name}>
                <th scope="row">{s.name}</th>
                <td>
                  <code>{s.cmd}</code>
                </td>
                <td className={s.ok ? "pass" : "fail"}>{s.ok ? "pass" : "fail"}</td>
                <td>{s.seconds}</td>
                <td>
                  <code>{s.tail.split("\n").slice(-2).join(" ")}</code>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section aria-labelledby="h-bundle">
        <h2 id="h-bundle">Bundle budget</h2>
        <p>
          Initial JavaScript and CSS: <strong>{report.budget.totalGzipKb} kB gzip</strong> against a
          limit of {report.budget.limitKbGzip} kB:{" "}
          <span className={report.budget.ok ? "pass" : "fail"}>
            {report.budget.ok ? "within budget" : "over budget"}
          </span>
          . The accessibility engine is a separate chunk loaded only when you press an audit button,
          so it does not count.
        </p>
        <table>
          <thead>
            <tr>
              <th scope="col">File</th>
              <th scope="col">kB</th>
              <th scope="col">kB gzip</th>
            </tr>
          </thead>
          <tbody>
            {report.bundle.map((b) => (
              <tr key={b.file}>
                <th scope="row">{b.file}</th>
                <td>
                  {b.kb}
                  {b.lazy ? " (loaded on demand)" : ""}
                </td>
                <td>{b.gzipKb}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
