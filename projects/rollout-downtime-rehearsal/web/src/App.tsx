import { useCallback, useEffect, useRef, useState } from "react";
import { applyFix, getSamples, rehearse, type Change } from "./api";
import { FactsForm, NumberField } from "./FactsForm";
import { Timeline } from "./Timeline";
import type { Outcome, PullRequest, Rehearsal, Release, Status } from "./types";
import { CAUSES, clock, count, effect } from "./view";

const WORDS: Record<Status, string> = { ship: "Ship", wait: "Wait", hold: "Hold" };
const MARKS: Record<Status, string> = { ship: "✓", wait: "◷", hold: "✕" };
const OUTCOMES: [Outcome, string][] = [["healthy", "Works"], ["never_ready", "Never gets ready"], ["errors", "Returns errors"]];
const RUSH_HOUR = 8;
const OWN = "own";
const STARTER = `apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-service
spec:
  replicas: 3
  selector:
    matchLabels: { app: my-service }
  template:
    metadata:
      labels: { app: my-service }
    spec:
      containers:
        - name: app
          image: my-service:1.0.0
          ports:
            - containerPort: 8080
`;

type Tab = "diff" | "manifests" | "facts";
type Draft = Change & { id: string; log: string };

// A reload keeps the open change. It stays in this tab.
const KEPT = "rehearsal";
const kept = (): Draft | null => {
  try {
    return JSON.parse(sessionStorage.getItem(KEPT) ?? "null");
  } catch {
    return null;
  }
};
const keep = (draft: Draft | null) => {
  try {
    if (draft) sessionStorage.setItem(KEPT, JSON.stringify(draft));
    else sessionStorage.removeItem(KEPT);
  } catch { /* storage is off or full: a reload then starts over */ }
};

const draftOf = (pr: PullRequest, release: Release): Draft => ({
  id: pr.id, live: pr.live, proposed: pr.proposed, facts: pr.facts, log: pr.boot_log, release, hour: RUSH_HOUR, next_deploy: false,
});

function ManifestBox({ label, value, onChange }: { label: string; value: string; onChange: (text: string) => void }) {
  return (
    <div>
      <label className="area">
        <span>{label}</span>
        <textarea rows={24} spellCheck={false} wrap="off" value={value} onChange={(e) => onChange(e.target.value)} />
      </label>
      <label className="upload">Open a file <input type="file" accept=".yaml,.yml,.txt" onChange={async (e) => {
        const file = e.target.files?.[0];
        if (file) onChange(await file.text());
        e.target.value = "";
      }} /></label>
    </div>
  );
}

export function App() {
  const [samples, setSamples] = useState<PullRequest[]>([]);
  const [release, setRelease] = useState<Release | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [data, setData] = useState<Rehearsal | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState<Tab>("diff");
  const [copied, setCopied] = useState(false);
  const [round, setRound] = useState(0);
  const asked = useRef(0);
  const fixes = useRef<HTMLElement>(null);
  const top = useRef<HTMLElement>(null);

  const load = useCallback(async () => {
    setError("");
    try {
      const { pull_requests, release: defaults } = await getSamples();
      setSamples(pull_requests);
      setRelease(defaults);
      setDraft(kept() ?? draftOf(pull_requests[0], defaults));
      setTab("diff");
      setRound((n) => n + 1);
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => void load(), [load]);
  const reset = () => {
    keep(null);
    void load();
  };

  useEffect(() => {
    if (!draft) return;
    keep(draft);
    const { id: _id, log: _log, ...change } = draft;
    const mine = ++asked.current;
    setBusy(true);
    const timer = setTimeout(async () => {
      try {
        const answer = await rehearse(change);
        if (mine === asked.current) {
          setData(answer);
          setError("");
        }
      } catch (e) {
        if (mine === asked.current) setError((e as Error).message);
      } finally {
        if (mine === asked.current) setBusy(false);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [draft]);

  if (!draft || !release) {
    return <main className="loading">{error ? <><p role="alert">{error}</p><button onClick={load}>Try again</button></> : <p>Rehearsing five pull requests…</p>}</main>;
  }

  const change = (part: Partial<Draft>) => {
    setCopied(false);
    setDraft((now) => now && { ...now, ...part });
  };
  const open = (next: Draft, on: Tab) => {
    setCopied(false);
    setDraft({ ...next, hour: draft.hour });
    setTab(on);
    setRound((n) => n + 1);
  };
  const fix = async (only?: string) => {
    const { id, log: _log, ...body } = draft;
    setBusy(true);
    try {
      const { proposed } = await applyFix(body, only);
      setDraft((now) => (now && now.id === id && now.proposed === draft.proposed ? { ...now, proposed } : now));
      setCopied(false);
      setTab("diff");
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(draft.proposed);
      setCopied(true);
    } catch {
      setTab("manifests");
    }
  };

  const status = data?.verdict.status ?? "wait";
  const fixable = data?.findings.filter((f) => f.fix) ?? [];
  const peak = Math.max(...draft.facts.traffic, 1);
  const sample = samples.find((s) => s.id === draft.id);
  const stale = busy || error !== "";

  return (
    <>
      <header>
        <div>
          <h1>Will this deploy drop requests?</h1>
          <p>For whoever approves the rollout. Pick a pull request and an hour, see which requests fail while Kubernetes
            replaces the pods, then apply the fixes. All services and traffic are invented.</p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>
      <div className="layout">
        <nav aria-label="Open pull requests">
          <h2>Open pull requests <small>at {clock(draft.hour)}</small></h2>
          <ul>
            {samples.map((pr) => {
              const s = pr.status_by_hour[draft.hour];
              return (
                <li key={pr.id}>
                  <button className="pr" aria-current={pr.id === draft.id} onClick={() => open(draftOf(pr, release), "diff")}>
                    <span className={`chip ${s}`}>{MARKS[s]} {WORDS[s]}</span>
                    <span><small>#{pr.number}</small> {pr.title}</span>
                  </button>
                </li>
              );
            })}
            <li>
              <button className="pr" aria-current={draft.id === OWN}
                onClick={() => open({ ...draftOf(samples[0], release), id: OWN, live: STARTER, proposed: STARTER, log: "",
                  facts: { ...samples[0].facts, rps_per_pod: 100, pull_s: 5, boot_s: 10, warm_s: 0, warm_path: "", db_pool: 0, db_max: 0, db_other: 0,
                    accept_failed: 0, traffic: samples[0].facts.traffic.map((n) => Math.round(n / 7)) } }, "manifests")}>
                <span className="chip own">+</span><span>Rehearse your own manifest</span>
              </button>
            </li>
          </ul>
        </nav>

        <main ref={top}>
          {error && <p className="error banner" role="alert">{error} {error.startsWith("The server") && <button onClick={() => change({})}>Try again</button>}</p>}
          {busy && <p className="working" role="status">Rehearsing…</p>}
          {data && (
            <div className={stale ? "stale" : ""} aria-busy={busy}>
              <section className={`verdict ${status}`} aria-live="polite">
                <div>
                  <p className="service">{sample ? `#${sample.number} ` : ""}{data.name}</p>
                  <h2><span aria-hidden="true">{MARKS[status]}</span> {data.verdict.title}</h2>
                  <p>{data.verdict.reason}</p>
                  {fixable.length > 0 && <button className="primary jump" onClick={() => fixes.current?.scrollIntoView({ behavior: "smooth" })}>
                    See why and fix it</button>}
                </div>
                <div className="switch" role="group" aria-label="Which deploy to rehearse">
                  <button aria-pressed={!draft.next_deploy} onClick={() => change({ next_deploy: false })}>This deploy</button>
                  <button aria-pressed={draft.next_deploy} onClick={() => change({ next_deploy: true })}>The one after it</button>
                </div>
              </section>

              <section>
                <h3>Deploy at <small>US Central. Bar height is traffic, the mark says if this change is safe at that hour.</small></h3>
                <div className="hours">
                  {data.hours.map((h) => (
                    <button key={h.hour} aria-pressed={h.hour === draft.hour} className={h.ok ? "ok" : "bad"} onClick={() => change({ hour: h.hour })}
                      title={`${clock(h.hour)}: ${count(h.rps)} requests/s, ${count(h.failed)} would fail`}
                      aria-label={`${clock(h.hour)}, ${count(h.rps)} requests per second, ${h.ok ? "safe" : `${count(h.failed)} would fail`}`}>
                      <span className="bar"><i style={{ height: `${Math.max(3, (h.rps / peak) * 100)}%` }} /></span>
                      <b>{h.ok ? "✓" : "✕"}</b>
                      <span>{String(h.hour).padStart(2, "0")}</span>
                    </button>
                  ))}
                </div>
              </section>

              <section>
                <h3>What happens <small>
                  {Object.entries(data.result.lost).sort((a, b) => b[1] - a[1]).map(([cause, n]) => `${count(n)} ${CAUSES[cause]}`).join(" · ") || "no request fails"}
                </small></h3>
                <Timeline data={data} />
              </section>

              <section ref={fixes}>
                <div className="row">
                  <h3>Why, and what to change</h3>
                  {fixable.length > 1 && <button className="primary" disabled={stale} onClick={() => fix()}>Apply all {fixable.length} fixes</button>}
                </div>
                {data.findings.length === 0 && <p className="hint">Nothing to change. Probes, surge, shutdown and database all hold at this hour.</p>}
                <ul className="findings">
                  {data.findings.map((f) => (
                    <li key={f.id} className={f.blocker ? "blocker" : ""}>
                      <div>
                        <h4>{f.title}</h4>
                        <p>{f.evidence}</p>
                        {f.fix && <p className="fix"><b>{f.fix}.</b> {effect(f)}</p>}
                      </div>
                      {f.fix ? <button disabled={stale} aria-label={`Apply fix: ${f.fix}`} onClick={() => fix(f.id)}>Apply fix</button> : <span className="nofix">no setting for this</span>}
                    </li>
                  ))}
                </ul>
                {data.notes.map((note) => <p key={note} className="hint">{note}</p>)}
              </section>

              <section>
                <h3>What if the new version is broken?</h3>
                <div className="row left">
                  <div className="switch" role="group" aria-label="The new version">
                    {OUTCOMES.map(([outcome, label]) => (
                      <button key={outcome} aria-pressed={draft.release.outcome === outcome}
                        onClick={() => change({ release: { ...draft.release, outcome } })}>{label}</button>
                    ))}
                  </div>
                  <label className="check"><input type="checkbox" checked={draft.release.rollback}
                    onChange={(e) => change({ release: { ...draft.release, rollback: e.target.checked } })} /> Automatic rollback</label>
                </div>
                {draft.release.outcome === "errors" && (
                  <div className="groups small">
                    {([["error_percent", "Answers that are wrong, %"], ["threshold_percent", "Alert at error rate, %"], ["window_s", "Measured over, s"], ["rollback_takes_s", "Rollback takes, s"]] as const).map(([key, label]) => (
                      <NumberField key={key} label={label} value={draft.release[key]} onChange={(n) => change({ release: { ...draft.release, [key]: n } })} />
                    ))}
                  </div>
                )}
              </section>
            </div>
          )}

          <section>
            <div className="row">
              <div className="tabs" role="tablist">
                {([["diff", "Diff"], ["manifests", "Edit manifests"], ["facts", "Service facts"]] as [Tab, string][]).map(([key, label]) => (
                  <button key={key} role="tab" aria-selected={tab === key} onClick={() => setTab(key)}>{label}</button>
                ))}
              </div>
              <button onClick={copy}>{copied ? "Copied" : "Copy this change"}</button>
            </div>
            {tab !== "diff" && (error
              ? <p className="error">{error} The result above is the last one that worked.</p>
              : <button className="result" onClick={() => top.current?.scrollIntoView({ behavior: "smooth" })}>Result: {data?.verdict.title ?? "…"}. Show it</button>)}
            {tab === "diff" && (data?.diff.length
              ? <pre className="diff">{data.diff.map((line, i) => <span key={i} className={i < 2 ? "at" : line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : line.startsWith("@") ? "at" : ""}>{line || " "}{"\n"}</span>)}</pre>
              : <p className="hint">Both sides are the same: this rehearses a restart, or a new image with the same settings.</p>)}
            {tab === "manifests" && (
              <>
                <p className="hint">Deployment, and if you have them the HorizontalPodAutoscaler and the Argo CD Application, separated by <code>---</code>. The server does not store what you paste.
                  {draft.id === OWN && <> Boot time, load and traffic are examples until you set yours under <b>Service facts</b>.</>}</p>
                <div className="two">
                  <ManifestBox label="Running now" value={draft.live} onChange={(live) => change({ live })} />
                  <ManifestBox label="This change" value={draft.proposed} onChange={(proposed) => change({ proposed })} />
                </div>
                <button onClick={() => change({ live: draft.proposed })}>Use this change as running now</button>
              </>
            )}
            {tab === "facts" && <FactsForm key={`${draft.id}-${round}`} facts={draft.facts} log={draft.log} onChange={(facts) => change({ facts })} />}
          </section>
        </main>
      </div>
    </>
  );
}
