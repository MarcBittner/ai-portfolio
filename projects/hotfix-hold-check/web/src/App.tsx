import { useCallback, useEffect, useRef, useState } from "react";
import { type Answer, assess, type Case, getIncidents, type Incident, type Plan, runOwn, type Settings } from "./api";
import { Axis, Strip } from "./Strip";
import { clock, DEFAULTS, explain, headline, span, VERDICT } from "./view";

const caseOf = (i: Incident): Case => ({
  fix: i.fix.trim(), argo: i.argo, git: i.git, previous: i.previous, live: i.live, policy: i.policy,
  settings: { ...DEFAULTS, ...i.settings },
});

const BOXES: [keyof Case & string, string, string][] = [
  ["argo", "Argo CD objects", "The Application, its parent Application and the AppProject: kubectl get -o yaml. Keep the tracking-id annotation."],
  ["git", "Git manifests", "What Argo CD renders: argocd app manifests APP --source git"],
  ["live", "Live objects (optional)", "Left empty, the cluster is taken to match Git. Add the autoscaler if there is one."],
  ["previous", "Previous Git manifests (optional)", "Needed for rollout undo, git revert and argocd app rollback."],
  ["policy", "Boundary policy", "authorizedRegistries and requireDigest. These are sample rules: put yours here, or empty the box."],
];

export default function App() {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [current, setCurrent] = useState<Incident | null>(null);
  const [input, setInput] = useState<Case | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [own, setOwn] = useState<Plan | null>(null);
  const [picked, setPicked] = useState("as-is");
  const [runbook, setRunbook] = useState("");
  const [checked, setChecked] = useState("");
  const [error, setError] = useState("");
  const [runError, setRunError] = useState("");
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);

  const check = useCallback(async (next: Case) => {
    const turn = ++latest.current;
    setBusy(true);
    setError("");
    setRunError("");
    try {
      const a = await assess(next);
      if (turn !== latest.current) return;
      const show = a.plans.find((p) => p.id === a.recommended) ?? a.plans[0];
      setAnswer(a);
      setOwn(null);
      setPicked(show.id);
      setRunbook(show.runbook);
      setChecked(JSON.stringify(next));
    } catch (e) {
      if (turn === latest.current) {
        setAnswer(null);
        setError((e as Error).message);
      }
    } finally {
      if (turn === latest.current) setBusy(false);
    }
  }, []);

  const open = useCallback((i: Incident) => {
    if (location.hash !== `#${i.id}`) history.pushState(null, "", `#${i.id}`);
    setCurrent(i);
    setInput(caseOf(i));
    void check(caseOf(i));
  }, [check]);

  const load = useCallback(() => {
    setError("");
    getIncidents().then((list) => {
      const named = list.find((i) => `#${i.id}` === location.hash);
      if (!named) history.replaceState(null, "", `#${list[0].id}`);
      setIncidents(list);
      open(named ?? list[0]);
    }).catch((e: Error) => setError(e.message));
  }, [open]);
  useEffect(load, [load]);
  useEffect(() => {
    const back = () => {
      const named = incidents.find((i) => `#${i.id}` === location.hash);
      if (named) open(named);
    };
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, [incidents, open]);

  if (!input || !current) {
    return <main><p className="lead">{error || "Loading the incidents..."}</p>{error && <button onClick={load}>Try again</button>}</main>;
  }

  const plans = answer ? [...answer.plans, ...(own ? [own] : [])] : [];
  const plan = plans.find((p) => p.id === picked);
  const asIs = answer?.plans[0];
  const stale = answer !== null && JSON.stringify(input) !== checked;
  const set = (key: keyof Case, value: string) => setInput({ ...input, [key]: value });
  const setting = <K extends keyof Settings>(key: K, value: Settings[K]) => {
    const next = { ...input, settings: { ...input.settings, [key]: value } };
    setInput(next);
    void check(next);
  };
  const pick = (p: Plan) => { setPicked(p.id); setRunbook(p.runbook); setRunError(""); };
  const useFix = (fix: string) => { const next = { ...input, fix }; setInput(next); void check(next); };
  const run = async () => {
    const turn = ++latest.current;
    setBusy(true);
    setRunError("");
    try {
      const p = await runOwn(JSON.parse(checked) as Case, runbook);
      if (turn !== latest.current) return;
      setOwn(p);
      setPicked("own");
    } catch (e) {
      if (turn === latest.current) setRunError((e as Error).message);
    } finally {
      if (turn === latest.current) setBusy(false);
    }
  };

  return (
    <main>
      <header>
        <div>
          <h1>Hotfix hold check</h1>
          <p className="lead">For the engineer on call. You are about to fix production by hand, and Argo CD may put the fault back. See when that happens, and which runbook makes the fix last.</p>
          <p className="lead">Pick an alert, or edit the command and press <b>Check this fix</b>.</p>
        </div>
        <button className="quiet" onClick={() => open(incidents[0])}>Reset sample data</button>
      </header>

      <nav aria-label="Incidents">
        {incidents.map((i) => (
          <button key={i.id} aria-pressed={i.id === current.id} onClick={() => open(i)}>{i.alert.split(" ")[0]}<small>{i.alert.split(" ")[1]}</small></button>
        ))}
      </nav>

      <section className="fix">
        <div className="ask">
          <p className="alert"><time>{clock(input.settings.start, 0).slice(0, 5)} UTC</time> {current.title}</p>
          <p>{current.story}</p>
          <label htmlFor="fix">The fix you are about to run</label>
          <textarea id="fix" spellCheck={false} rows={4} value={input.fix} onChange={(e) => set("fix", e.target.value)} />
          <button className="main" disabled={busy} onClick={() => check(input)}>Check this fix</button>
          {stale && !busy && <span className="note">Edited. Press Check this fix to see the new result.</span>}
        </div>
        <div className="verdict" aria-live="polite">
          {error && <p className="problem">{error}</p>}
          {answer && asIs && (
            <>
              <p className="small">If you run it now and do nothing else</p>
              <h2 className={VERDICT[asIs.verdict].tone}>{headline(asIs)}</h2>
              <p>{explain(asIs, answer.start)}</p>
              <ul className="fields">
                {answer.fields.slice(0, 4).map((f) => (
                  <li key={f.object + f.path}><code>{f.path.split(".").slice(-3).join(".")}</code> <s>{shorten(f.from)}</s> <b>{shorten(f.to)}</b></li>
                ))}
                {answer.fields.length > 4 && <li>and {answer.fields.length - 4} more fields</li>}
              </ul>
              {answer.rewrite && (
                <div className="rewrite">
                  <p>{answer.rewrite.why}</p>
                  <pre>{answer.rewrite.fix}</pre>
                  <button onClick={() => useFix(answer.rewrite!.fix)}>Use this command instead</button>
                </div>
              )}
            </>
          )}
        </div>
      </section>

      {answer && (
        <section>
          <h2>Ways to ship it</h2>
          <p className={answer.recommended ? "advice" : "advice none"}>
            <b>{answer.recommended ? `Recommended: ${answer.plans.find((p) => p.id === answer.recommended)!.title}` : "No plan to recommend"}.</b> {answer.reason}
          </p>
          <div className="knobs">
            <NumberField label="Emergency review takes" unit="min" value={input.settings.reviewMinutes} max={720} onSet={(v) => setting("reviewMinutes", v)} />
            <NumberField label="A cluster change must save" unit="min" value={input.settings.gainMinutes} max={720} onSet={(v) => setting("gainMinutes", v)} />
            <NumberField label="Next merge in the repo after" unit="min" value={input.settings.nextMergeMinutes} max={1440} onSet={(v) => setting("nextMergeMinutes", v)} />
            <label className="tick"><input type="checkbox" checked={input.settings.allowHold} onChange={(e) => setting("allowHold", e.target.checked)} /> Allow skip-reconcile (alpha)</label>
          </div>
          <p className="note">Press a plan to see its runbook and what happens, below the table.</p>
          <div className="scroll">
            <table className="plans">
              <thead><tr><th>Plan</th><th>Result over 24 hours</th><th className="time"><Axis /></th><th>Helps after</th><th>Auto-sync off</th></tr></thead>
              <tbody>
                {plans.map((p) => (
                  <tr key={p.id} className={p.id === picked ? "picked" : ""} onClick={() => pick(p)}>
                    <td><button className="link" aria-pressed={p.id === picked}>{p.title}</button>{p.id === answer.recommended && <em>Recommended</em>}</td>
                    <td><span className={`tag ${VERDICT[p.verdict].tone}`}>{VERDICT[p.verdict].label}{p.undone ? ` after ${span(p.undone.at)}` : ""}</span></td>
                    <td className="time"><Strip plan={p} /></td>
                    <td data-label="Helps after">{p.reliefAt === null ? "never" : span(p.reliefAt)}</td>
                    <td data-label="Auto-sync off">{p.appOff ? `${answer.app}: ${span(p.appOff)}` : "no"}{p.parentOff > 0 && <><br />{answer.parent}: {span(p.parentOff)}</>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="legend">
            <i className="fix in" /> fix in place <i className="fix out" /> not in place <i className="fix unread" /> set, pods have not read it <i className="fix latent" /> undone, lost at the next restart <i className="paused" /> auto-sync off, app <i className="paused parent" /> and parent
          </p>
          <p className="note">The time a rollout needs is not counted: add it to Helps after.</p>
          {answer.findings.length > 0 && <ul className="findings">{answer.findings.map((f) => <li key={f.text} className={f.tone}>{f.text}</li>)}</ul>}
        </section>
      )}

      {answer && plan && (
        <section className="detail">
          <h2>{plan.title} <span className={`tag ${VERDICT[plan.verdict].tone}`}>{VERDICT[plan.verdict].label}{plan.undone ? ` after ${span(plan.undone.at)}` : ""}</span></h2>
          <div className="two">
            <div>
              <label htmlFor="runbook">Runbook (edit it and run it again)</label>
              <textarea id="runbook" spellCheck={false} rows={Math.min(16, Math.max(7, runbook.split("\n").length * 2))} value={runbook} onChange={(e) => setRunbook(e.target.value)} />
              <button className="main" disabled={busy} onClick={run}>Run this runbook</button>
              {runError && <p className="problem">{runError}</p>}
              <p className="note">Commands: kubectl, argocd app, git merge hotfix, git revert HEAD, wait 5m. They run 10 s apart. The wait and git lines stand for what you do by hand. Nothing here reaches a real cluster.</p>
            </div>
            <div>
              <h3>What happens</h3>
              <ol className="log">
                {plan.events.map((e, n) => (
                  <li key={n} className={e.tone}><time>{clock(answer.start, e.at)}</time><b>{e.who}</b><span>{e.text}</span></li>
                ))}
              </ol>
            </div>
          </div>
          <div className="two">
            <div>
              <h3>The hotfix branch</h3>
              {answer.diff ? <Diff text={answer.diff} /> : <p>{answer.hotfixProblem ? `There is none: ${answer.hotfixProblem}.` : "There is none: no declared field changes."}</p>}
              {answer.diff && !answer.layoutKept && <p className="note">The layout of your file could not be kept. The change is shown on reformatted YAML.</p>}
            </div>
            <div>
              <h3>Emergency change record</h3>
              <RecordBox text={plan.record} name={answer.app} />
            </div>
          </div>
        </section>
      )}

      <details>
        <summary>Check your own application</summary>
        <p>Paste your manifests, type your command above and press Check this fix. Nothing is stored. Leave Secrets out.</p>
        <div className="boxes">
          {BOXES.map(([key, label, hint]) => (
            <div key={key}>
              <label htmlFor={key}>{label}</label>
              <p className="note">{hint}</p>
              <textarea id={key} spellCheck={false} rows={12} value={input[key] as string} onChange={(e) => set(key, e.target.value)} />
            </div>
          ))}
          <div className="knobs column">
            <label>Clock at the start (UTC)
              <input type="datetime-local" value={input.settings.start.slice(0, 16)} onChange={(e) => e.target.value && setting("start", `${e.target.value}:00Z`)} />
            </label>
            <NumberField label="Next release of this app after" unit="min" value={input.settings.nextReleaseMinutes} max={1440} onSet={(v) => setting("nextReleaseMinutes", v)} />
            <NumberField label="Self-heal reacts after" unit="s" min={1} value={input.settings.selfHealSeconds} max={600} onSet={(v) => setting("selfHealSeconds", v)} />
            <NumberField label="Argo CD sees a merge after" unit="s" min={1} value={input.settings.gitPollSeconds} max={3600} onSet={(v) => setting("gitPollSeconds", v)} />
            <p className="note">0 minutes switches a merge or release off.</p>
          </div>
        </div>
        <button className="main" disabled={busy} onClick={() => { void check(input); document.querySelector(".fix")?.scrollIntoView({ behavior: "smooth" }); }}>Check my application</button>
      </details>
      <footer>All applications, incidents and registries here are invented. The rules follow Argo CD 3.6.</footer>
    </main>
  );
}

function shorten(v: unknown): string {
  if (v === null || v === undefined) return "not set";
  const s = typeof v === "object" ? JSON.stringify(v) : String(v);
  const [image, digest] = s.split("@sha256:");
  const text = digest ? `${image.split("/").pop()}@${digest.slice(0, 8)}` : s;
  return text.length > 60 ? `${text.slice(0, 57)}...` : text;
}

function NumberField(props: { label: string; unit: string; value: number; min?: number; max: number; onSet: (v: number) => void }) {
  const [text, setText] = useState(String(props.value));
  useEffect(() => setText(String(props.value)), [props.value]);
  const commit = () => {
    const v = Math.round(Number(text));
    if (text.trim() === "" || !Number.isFinite(v)) return setText(String(props.value));
    const fit = Math.min(Math.max(v, props.min ?? 0), props.max);
    setText(String(fit));
    if (fit !== props.value) props.onSet(fit);
  };
  return (
    <label>{props.label} <span><input type="number" min={props.min ?? 0} max={props.max} value={text} onChange={(e) => setText(e.target.value)}
      onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} /> {props.unit}</span></label>
  );
}

function Diff({ text }: { text: string }) {
  const tone = (l: string) => (/^(\+\+\+|---|@@)/.test(l) ? "head" : l[0] === "+" ? "add" : l[0] === "-" ? "del" : "");
  return <pre className="diff">{text.split("\n").map((l, n) => <span key={n} className={tone(l)}>{l || " "}{"\n"}</span>)}</pre>;
}

function RecordBox({ text, name }: { text: string; name: string }) {
  const [copied, setCopied] = useState("");
  useEffect(() => setCopied(""), [text]);
  const download = () => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `emergency-change-${name}.md` });
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <>
      <pre className="record">{text}</pre>
      <button onClick={() => navigator.clipboard.writeText(text).then(() => setCopied("Copied"), () => setCopied("The browser did not allow it: use Download"))}>Copy record</button>{" "}
      <button onClick={download}>Download record</button> <span className="note" role="status">{copied}</span>
    </>
  );
}
