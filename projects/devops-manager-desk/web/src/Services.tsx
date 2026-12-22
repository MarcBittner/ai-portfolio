import { useEffect, useState } from "react";
import type { Desk, Finding, Review, Run } from "./types";
import { firstName, signed } from "./view";

type Files = { manifest: string; terraform: string };

export default function Services({ desk, run }: { desk: Desk; run: Run }) {
  const [name, setName] = useState("session-gateway");
  const [files, setFiles] = useState<Files | null>(null);
  const [review, setReview] = useState<Review | null>(null);
  const [passing, setPassing] = useState<Files | null>(null);
  const service = desk.services.find((s) => s.name === name)!;

  useEffect(() => {
    let live = true;
    setFiles(null);
    setReview(null);
    void run<Files>(`/api/services/${name}/files`).then((f) => live && setFiles(f));
    void run<Files>("/api/services/document-sync/files").then((f) => live && setPassing(f));
    return () => { live = false; };
  }, [name, run]);

  const example = () => {
    if (!passing) return;
    const swap = (t: string) => t.split("document-sync").join(name);
    setFiles({ manifest: swap(passing.manifest), terraform: swap(passing.terraform) });
    setReview(null);
  };

  const track = (f: Finding) =>
    void run("/api/actions", "POST", { title: `${f.fix} (${name})`.slice(0, 120), owner: service.owner, service: name });

  return (
    <>
      <section className="panel">
        <h2>Delivery, reliability and AWS cost per service, last 4 weeks</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Service</th><th>Owner</th><th>Deploys per week</th><th>Lead time (hours)</th><th>Change failure</th><th>Time to restore (min)</th><th>AWS month</th><th>Readiness</th></tr></thead>
            <tbody>
              {desk.services.map((s) => (
                <tr key={s.name} className={s.name === name ? "selected" : ""}>
                  <td><button className="quiet" onClick={() => setName(s.name)}>{s.name}</button></td>
                  <td>{firstName(desk.engineers, s.owner)}</td>
                  <td>{s.deploys_per_week}</td><td>{s.lead_hours}</td><td>{s.failure_percent}%</td><td>{s.restore_minutes}</td>
                  <td>${s.cost.toLocaleString("en-US")} ({signed(s.cost_change_percent)})</td>
                  <td><span className={s.ready ? "badge" : "badge overdue"}>{s.ready ? "Ready" : `${s.blockers} blockers`}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="panel">
        <h2>Production readiness review: {name}</h2>
        {files && (
          <>
            <div className="grid">
              <label>Kubernetes manifest (EKS)
                <textarea rows={18} spellCheck={false} value={files.manifest} onChange={(e) => setFiles({ ...files, manifest: e.target.value })} />
              </label>
              <label>Terraform (AWS)
                <textarea rows={18} spellCheck={false} value={files.terraform} onChange={(e) => setFiles({ ...files, terraform: e.target.value })} />
              </label>
            </div>
            <p className="row">
              <button onClick={async () => setReview(await run<Review>(`/api/services/${name}/review`, "POST", files))}>Run readiness review</button>
              <button className="quiet" onClick={example}>Load a passing example</button>
            </p>
          </>
        )}
        {review && (
          <div aria-live="polite">
            <p className={review.ready ? "ok" : "warn"}>
              {review.ready ? "Ready for production" : "Not ready for production"}: {review.blockers} blockers, {review.warnings} warnings.
            </p>
            <ul>
              {review.findings.map((f, i) => (
                <li key={i}>
                  <span><span className={f.level === "blocker" ? "badge overdue" : "badge at-risk"}>{f.level}</span> {f.where}: {f.problem}. Fix: {f.fix}.</span>
                  {desk.actions.some((a) => !a.done && a.title === `${f.fix} (${name})`)
                    ? <small>Tracked, {firstName(desk.engineers, service.owner)}</small>
                    : <button className="quiet" onClick={() => track(f)}>Assign to {firstName(desk.engineers, service.owner)}</button>}
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>
    </>
  );
}
