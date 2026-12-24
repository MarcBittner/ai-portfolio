import { Fragment, useEffect, useRef, useState } from "react";
import { ApiError, call, type Cell, type Files, type Report, type Result, type Service, type Step } from "./api";
import { FilesPanel } from "./FilesPanel";

const SHORT: Record<string, string> = {
  ok: "Nothing open",
  drift: "Clear, but git names another image",
  unsynced: "Merged, never synced",
  promote: "Built, not promoted",
  rebuild: "Not rebuilt since the base fix",
  cache: "Layer cache keeps the old package",
  pinned: "Old version pinned in Dockerfile",
  base: "Shared base is stale",
  unsigned: "Unsigned, gate refuses it",
  unproven: "No record of what runs",
  nofix: "No fix published",
  unknown: "Missing records",
  blocked: "Upstream still vulnerable",
};
const LABEL = { clean: "clear", exposed: "exposed", unproven: "unproven", absent: "not deployed" };
const GROUPS: [Step["kind"], string][] = [
  ["base", "Rebuild the shared base"],
  ["pr", "Pull requests"],
  ["build", "Builds"],
  ["promote", "Promotions and syncs, one environment at a time"],
  ["nochange", "Skipped: nothing to commit"],
  ["refused", "Refused by the promotion gate"],
  ["cannot", "Cannot be closed from here"],
];
const STORE = "fixreach-workspace-2";

type Plan = Result;
type Saved = { files: Files; report: Report };

function saved(): Saved | null {
  try {
    const kept = JSON.parse(sessionStorage.getItem(STORE) ?? "null");
    return kept?.files && kept?.report?.headline ? kept : null;
  } catch {
    return null;
  }
}

const brief = (digest: string) => digest.replace("sha256:", "").slice(0, 10);

function CellView({ cell }: { cell: Cell }) {
  const packages = [...new Set(cell.open.map((o) => o.package))].join(", ");
  return (
    <span className={`pill ${cell.state}`}>
      {LABEL[cell.state]}
      {packages && <small>{packages}</small>}
    </span>
  );
}

export function Steps({ steps }: { steps: Step[] }) {
  return (
    <>
      {GROUPS.map(([kind, title]) => {
        const group = steps.filter((s) => s.kind === kind);
        if (!group.length) return null;
        return (
          <section key={kind} className={`group ${kind}`}>
            <h3>
              {title} <span>{group.length}</span>
            </h3>
            <ol>
              {group.map((step, i) => (
                <li key={i}>
                  {step.title}
                  {step.diff && (
                    <pre className="diff">
                      {step.diff.trimEnd().split("\n").map((line, n) => (
                        <div key={n} className={line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : ""}>
                          {line || " "}
                        </div>
                      ))}
                    </pre>
                  )}
                </li>
              ))}
            </ol>
          </section>
        );
      })}
    </>
  );
}

export default function App() {
  const [files, setFiles] = useState<Files>({});
  const [report, setReport] = useState<Report | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [done, setDone] = useState<{ title: string; steps: Step[] } | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const top = useRef<HTMLElement>(null);
  const result = useRef<HTMLDivElement>(null);

  function keep(next: Saved) {
    setFiles(next.files);
    setReport(next.report);
    setPlan(null);
    try {
      sessionStorage.setItem(STORE, JSON.stringify(next));
    } catch {
      /* storage can be blocked; the page works without it */
    }
  }

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(String(e)));
    } finally {
      setBusy(false);
    }
  }

  const reset = () =>
    run(async () => {
      keep(await call<Saved>("/api/sample"));
      setDone(null);
      setOpen(null);
    });

  useEffect(() => {
    const before = saved();
    if (before) keep(before);
    else reset();
  }, []);

  useEffect(() => {
    const target = plan || error ? result.current : done ? top.current : null;
    target?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [plan, done, error]);

  const summary = (r: Report) => {
    const { exposed, unproven, total, env } = r.headline;
    return `${exposed} of ${total} services in ${env} exposed${unproven ? `, ${unproven} unproven` : ""}.`;
  };

  const usualFix = () =>
    run(async () => {
      const out = await call<Result>("/api/shortcut", { files });
      keep(out);
      setDone({ title: `Rebuilt everything with the layer cache on and promoted. Now ${summary(out.report)}`, steps: out.steps });
    });

  const showPlan = () =>
    run(async () => {
      setDone(null);
      setPlan(await call<Plan>("/api/plan", { files }));
    });

  const applyPlan = () => {
    if (!plan) return;
    keep(plan);
    setDone({ title: `Plan applied. Now ${summary(plan.report)}`, steps: plan.steps });
  };

  const promote = (service: string, env: string) =>
    run(async () => {
      const out = await call<Result>("/api/promote", { files, service, env });
      keep(out);
      setDone({ title: `Done: ${out.steps[0].title}. Now ${summary(out.report)}`, steps: [] });
    });

  const check = (next: Files) =>
    run(async () => {
      keep({ files: next, report: await call<Report>("/api/evaluate", { files: next }) });
      setDone(null);
    });

  const head = report?.headline;
  const closed = head && head.exposed === 0 && head.unproven === 0;
  const settled = report?.services.every((s) => s.code === "ok");

  const todo = plan ? plan.steps.filter((s) => s.kind !== "cannot" && s.kind !== "refused").length : 0;

  return (
    <main>
      <header>
        <div>
          <h1>The base image fix is merged. Is customer still exposed?</h1>
          <p>
            For platform teams. This compares the image digest each pod runs with what is inside that image, and shows
            what stops the fix for each service.
          </p>
        </div>
      </header>

      {head && (
        <section ref={top} className={`headline ${closed ? "good" : "bad"}`}>
          <strong>
            {head.exposed} of {head.total}
          </strong>
          <div>
            services in <b>{head.env}</b> still run a vulnerable package
            <small>
              {head.unproven > 0 && `${head.unproven} more ${head.unproven > 1 ? "run" : "runs"} an image nobody can identify`}
              {head.unproven > 0 && head.oldest_days != null && " · "}
              {head.oldest_days != null && `oldest advisory is ${head.oldest_days} days old on ${head.today}`}
            </small>
            <small>
              {report.advisories.map((a) => (
                <span key={a.id + a.package} className="advisory">
                  {a.severity} {a.id} {a.package}
                </span>
              ))}
            </small>
          </div>
        </section>
      )}

      <p>
        {settled
          ? "Nothing is left to do. Reset the sample to start again, or check your own files below."
          : "Try the usual fix and see what stays exposed. Then open the plan that closes the rest."}
      </p>
      <div className="actions">
        <button onClick={usualFix} disabled={busy || !report || settled}>
          Try the usual fix: rebuild all and promote
        </button>
        <button className="primary" onClick={showPlan} disabled={busy || !report || settled}>
          Show the fix plan
        </button>
        <button onClick={reset} disabled={busy}>
          Reset sample data
        </button>
        {busy && <span role="status">Working…</span>}
      </div>

      <div ref={result}>
        {error && (
          <div className="error" role="alert">
            {error.message}
            {error.file && ". The table still shows the last files that could be read."}
          </div>
        )}
        {plan && (
          <section className="panel">
            <div className="panel-head">
              <h2>
                {todo
                  ? `Fix plan: ${todo} ${todo > 1 ? "steps" : "step"}, in order. After it, ${summary(plan.report)}`
                  : "No step can clear the rest yet. The reason is below."}
              </h2>
              {todo > 0 && (
                <button className="primary" onClick={applyPlan} disabled={busy}>
                  Apply the plan
                </button>
              )}
            </div>
            <Steps steps={plan.steps} />
          </section>
        )}
        {done && !plan && !error && (
          <section className="panel">
            <h2>{done.title}</h2>
            {done.steps.length > 0 && (
              <details>
                <summary>What ran ({done.steps.length} steps)</summary>
                <Steps steps={done.steps} />
              </details>
            )}
          </section>
        )}
      </div>

      {report && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Service</th>
                {report.environments.map((env) => (
                  <th key={env}>{env}</th>
                ))}
                <th>What is stopping it</th>
              </tr>
            </thead>
            <tbody>
              {report.services.map((service: Service) => (
                <Fragment key={service.name}>
                  <tr className={open === service.name ? "selected" : ""}>
                    <td className="name">
                      <button
                        className="link"
                        aria-expanded={open === service.name}
                        onClick={() => setOpen(open === service.name ? null : service.name)}
                      >
                        {open === service.name ? "▾" : "▸"} {service.name}
                      </button>
                    </td>
                    {report.environments.map((env) => (
                      <td key={env} data-label={env}>
                        <CellView cell={service.cells[env]} />
                      </td>
                    ))}
                    <td className={service.code === "ok" ? "reason muted" : "reason"}>{SHORT[service.code]}</td>
                  </tr>
                  {open === service.name && (
                    <tr className="detail">
                      <td colSpan={report.environments.length + 2}>
                        <div>
                          <p>
                            <b>{service.why}</b> {service.fix}
                          </p>
                          <ul>
                            {service.evidence.map((line, i) => (
                              <li key={i}>{line}</li>
                            ))}
                            {report.environments.map((env) => {
                              const cell = service.cells[env];
                              return (
                                <li key={env}>
                                  <b>{env}</b>: pods run {cell.digests.map(brief).join(" and ") || "nothing"}
                                  {cell.why && ` (${cell.why})`}, git names {cell.git ? brief(cell.git) : "no digest"}
                                  {cell.open.length > 0 &&
                                    `. Open: ${cell.open.map((o) => `${o.package} ${o.installed}`).join(", ")}`}
                                </li>
                              );
                            })}
                          </ul>
                          <div className="actions">
                            {report.environments.map((env) => (
                              <button
                                key={env}
                                disabled={busy || service.cells[env].state === "absent"}
                                onClick={() => promote(service.name, env)}
                              >
                                Promote to {env}
                              </button>
                            ))}
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {report && <FilesPanel files={files} busy={busy} onCheck={check} />}
      <footer>All services, images and advisories are invented. Builds, promotions and syncs are worked out from the files. No cluster or
        registry is contacted.</footer>
    </main>
  );
}
