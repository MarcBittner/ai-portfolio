import { useEffect, useState } from "react";
import { PlatformView, get } from "../api";
import { ms } from "../format";

const ORDER = ["terraform", "k8s", "argocd", "ci", "slo", "Dockerfile"] as const;

function kind(path: string): (typeof ORDER)[number] {
  if (path.includes("terraform")) return "terraform";
  if (path.includes("/k8s/")) return "k8s";
  if (path.includes("argocd")) return "argocd";
  if (path.includes("workflows")) return "ci";
  if (path === "slo.yaml") return "slo";
  return "Dockerfile";
}

const LABEL: Record<(typeof ORDER)[number], string> = {
  terraform: "Terraform module call",
  k8s: "Kubernetes manifests",
  argocd: "Argo CD application",
  ci: "CI pipeline",
  slo: "slo.yaml",
  Dockerfile: "Dockerfile",
};

export function Platform({ tick }: { tick: number }) {
  const [view, setView] = useState<PlatformView | null>(null);
  const [open, setOpen] = useState<(typeof ORDER)[number]>("terraform");

  useEffect(() => {
    void get<PlatformView>("/api/platform").then(setView);
  }, [tick]);

  if (!view) return <p>Loading platform view...</p>;
  const m = view.metrics;
  const files = Object.entries(view.files).map(([path, text]) => ({ path, text, k: kind(path) }));
  const current = files.find((f) => f.k === open);

  return (
    <div data-t="platform">
      <section className="tiles" data-t="slo">
        <div className="tile">
          <span>Queue depth</span>
          <strong>{m.depth}</strong>
        </div>
        <div className="tile">
          <span>Publishes</span>
          <strong>{m.published}</strong>
        </div>
        <div className="tile">
          <span>Latency p50 / p95</span>
          <strong>
            {ms(m.latency_p50_ms)} / {ms(m.latency_p95_ms)}
          </strong>
        </div>
        <div className="tile">
          <span>Rate-limit waits</span>
          <strong>{m.rate_limit_waits}</strong>
        </div>
        <div className={`tile ${m.slo.meeting_objective ? "" : "alert"}`}>
          <span>
            SLO: {m.slo.objective_pct}% of publishes within {ms(m.slo.threshold_ms)}
          </span>
          <strong>{m.slo.sli_pct}%</strong>
          <small>
            {m.slo.bad_events} bad of {m.slo.events} events · error budget left {m.slo.budget_remaining_pct}%
          </small>
          <div className="bar">
            <i style={{ width: `${m.slo.budget_remaining_pct}%` }} />
          </div>
        </div>
      </section>
      <p className="muted">
        The first 150 events are seeded synthetic history; every publish you run adds to the numbers. Listings
        that fail validation are data errors and are not counted against the SLO.
      </p>

      <section className="panel">
        <h3>Generated for the channel-worker service</h3>
        <p>
          A Go queue consumer that calls the four adapters. These files come from baseplate&apos;s template
          engine (tested code, no model) and are shown, not applied to any cloud account.
        </p>
        <div className="filetabs">
          {ORDER.map((k) => (
            <button key={k} className={open === k ? "on" : ""} data-file={k} onClick={() => setOpen(k)}>
              {LABEL[k]}
            </button>
          ))}
        </div>
        {current && (
          <>
            <p className="muted">{current.path}</p>
            <pre className="code" data-t="file">
              {current.text}
            </pre>
          </>
        )}
      </section>
    </div>
  );
}
