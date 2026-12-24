import yaml from "js-yaml";
import { useMemo, useState } from "react";
import { group, headline, node } from "./describe";
import { reviewComment } from "./engine/comment";
import { apply, MAX_CHARS, parse } from "./engine/input";
import { review, type Review } from "./engine/review";
import { suggest, type Suggestion } from "./engine/suggest";
import type { Check, Hop, LogEvent } from "./engine/types";
import { SAMPLES, type Fix } from "./sample/changes";
import { ESTATE } from "./sample/estate";
import { WEEK } from "./sample/history";

const OWN = { id: "own", tab: "Your change", title: "Your change", reason: "Paste or upload a change below, then press Review change.", needs: [] as Check[], change: "", fixes: [] as Fix[] };
const TABS = [...SAMPLES, OWN];

const COVER = {
  fires: "a rule pages",
  excluded: "rule skips this actor",
  "not-collected": "log not collected",
  unwatched: "no rule",
};

function run(estate: string, change: string, needs: Check[]): { result?: Review; error?: string } {
  try {
    return { result: review(estate, change, WEEK, needs) };
  } catch (e) {
    return { error: (e as Error).message };
  }
}

export function App() {
  const [tab, setTab] = useState(SAMPLES[0].id);
  const [estate, setEstate] = useState(ESTATE);
  const [change, setChange] = useState(SAMPLES[0].change);
  const [draft, setDraft] = useState({ estate: ESTATE, change: SAMPLES[0].change });
  const [fixed, setFixed] = useState("");
  const sample = TABS.find((s) => s.id === tab)!;
  const { result, error } = useMemo(() => run(estate, change, sample.needs), [estate, change, sample]);

  const load = (nextEstate: string, nextChange: string, note = "") => {
    setEstate(nextEstate);
    setChange(nextChange);
    setDraft({ estate: nextEstate, change: nextChange });
    setFixed(note);
  };
  const open = (id: string) => {
    setTab(id);
    load(estate, TABS.find((s) => s.id === id)!.change);
  };
  const reset = () => {
    setTab(SAMPLES[0].id);
    load(ESTATE, SAMPLES[0].change);
  };

  return (
    <main>
      <header>
        <div>
          <h1>Can this change let one identity sign a mint alone?</h1>
          <p>Change review for IAM, KMS, Kubernetes, Argo CD and GitHub settings. All data is invented.</p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>

      <nav aria-label="Changes to review">
        {TABS.map((s) => (
          <button key={s.id} className={s.id === tab ? "on" : ""} aria-pressed={s.id === tab} onClick={() => open(s.id)}>
            {s.tab}
          </button>
        ))}
      </nav>

      <section className="request">
        <h2>{sample.title}</h2>
        <p>{sample.reason}</p>
        {result && result.changes.length > 0 && (
          <ul className="chips">
            {result.changes.map((c) => (
              <li key={c.id} className={c.action}>
                <b>{c.action}</b> {c.id.replace(/^(k8s|aws)\//, "").replace("//", "/")}
              </li>
            ))}
          </ul>
        )}
      </section>

      {error && <p className="error" role="alert">{error}</p>}
      {result && (result.changes.length > 0 || result.unread.length > 0 || tab !== "own") && (
        <Findings
          key={tab + change + estate}
          result={result}
          estate={estate}
          change={change}
          needs={sample.needs}
          fixes={sample.fixes}
          fixed={fixed}
          title={sample.title}
          onFix={(f) => load(estate, f.text, f.label)}
          onUndo={() => load(estate, sample.change)}
          onRule={(s) => {
            // A newer version of a rule replaces the older one, because both carry the same id.
            load(`${estate.trimEnd()}\n---\n${s.yaml}`, change, fixed);
          }}
        />
      )}

      <Editor
        key={tab}
        start={tab === "own"}
        draft={draft}
        setDraft={setDraft}
        onReview={() => load(draft.estate, draft.change)}
      />
    </main>
  );
}

interface FindingsProps {
  result: Review;
  estate: string;
  change: string;
  needs: Check[];
  fixes: Fix[];
  fixed: string;
  title: string;
  onFix: (f: Fix) => void;
  onUndo: () => void;
  onRule: (s: Suggestion) => void;
}

function Findings({ result, estate, change, needs, fixes, fixed, title, onFix, onUndo, onRule }: FindingsProps) {
  const fresh = result.newRoutes.length > 0;
  const groups = group(fresh ? result.newRoutes : result.openRoutes);
  const [picked, setPicked] = useState(0);
  const [hopAt, setHopAt] = useState<number | null>(null);
  const shown = groups[Math.min(picked, groups.length - 1)];
  const head = headline(result);

  const logs = useMemo(() => {
    const items = apply(parse(estate).items, parse(change).items);
    return new Set(items.filter((r) => r.kind === "LogCollection").flatMap((r) => (r.body.sources as string[] | undefined) ?? []));
  }, [estate, change]);
  const ideas = shown && !shown.route.seen ? suggest(shown.route, WEEK, logs) : [];

  return (
    <>
      <section className={`verdict ${result.verdict}`} aria-live="polite">
        <strong>{head.word}</strong>
        <div>
          {head.lines.map((l) => <p key={l}>{l}</p>)}
          {fixed && (
            <p className="applied">
              Showing the change with the fix “{fixed}”. <button onClick={onUndo}>Undo fix</button>
            </p>
          )}
        </div>
      </section>

      {shown && (
        <section>
          <h3>{fresh ? "New routes to a signature" : "Routes open before this change"}</h3>
          <div className="who">
            {groups.map((g, i) => (
              <button key={g.starts.join()} className={g === shown ? "on" : ""} aria-pressed={g === shown} onClick={() => { setPicked(i); setHopAt(null); }}>
                {g.starts.map((s) => node(s).name).join(", ")}
                <small>{node(g.starts[0]).kind === "Person" ? "one engineer" : "one stolen pod token"} · {g.route.seen ? "pages" : "silent"}</small>
              </button>
            ))}
          </div>
          <ol className="route">
            <li className="from">
              <small>{node(shown.route.start).kind}</small>
              <b>{shown.starts.map((s) => node(s).name).join(" or ")}</b>
            </li>
            {shown.route.hops.map((h, i) => (
              <li key={h.to + h.how} className={h.to.startsWith("sign:") ? "goal" : ""}>
                <button onClick={() => setHopAt(hopAt === i ? null : i)} aria-expanded={hopAt === i}>
                  <span className="does">{h.text}</span>
                  <b>{node(h.to).name}</b>
                  <span className={`cover ${h.coverage.status}`}>{COVER[h.coverage.status]}</span>
                </button>
              </li>
            ))}
          </ol>
          {hopAt === null ? <p className="hint">Press a step to see what grants it and what it writes to the log.</p> : <Evidence hop={shown.route.hops[hopAt]} estate={estate} change={change} />}
        </section>
      )}

      <div className="pair">
        <section>
          <h3>Fix it, and keep what the change is for</h3>
          {needs.length > 0 && (
            <ul className="needs">
              {needs.map((c) => {
                const ok = !result.unmet.some((u) => u.label === c.label);
                return <li key={c.label} className={ok ? "ok" : "no"}>{ok ? "✓ works: " : "✗ broken: "}{c.label}</li>;
              })}
            </ul>
          )}
          <div className="fixes">
            {fixes.map((f) => (
              <button key={f.label} className={fixed === f.label ? "on" : ""} aria-pressed={fixed === f.label} onClick={() => onFix(f)}>
                {f.label}
              </button>
            ))}
          </div>
          {result.changes.length > 1 && <LeaveOut result={result} estate={estate} change={change} needs={needs} />}
          {fixes.length === 0 && result.changes.length <= 1 && <p className="hint">{result.verdict === "block" ? "Edit the change below and review it again." : "Nothing to fix."}</p>}
        </section>

        <section>
          <h3>Would anyone notice?</h3>
          {ideas.length > 0 ? (
            <>
              <p>No step of this route pages today. Candidate rules, replayed against it and against one week of logs:</p>
              <ul className="ideas">
                {ideas.map((s) => (
                  <li key={s.rule.id}>
                    <div>
                      <b>{s.rule.title}</b>
                      <small>
                        step {s.hop + 1} · {s.fires ? "catches it" : "misses it"} · {s.noise} alerts last week
                      </small>
                    </div>
                    <button disabled={!s.usable} onClick={() => onRule(s)} title={s.usable ? "" : "It would miss this route or page too often"}>
                      Add rule
                    </button>
                    <details>
                      <summary>Rule</summary>
                      <pre>{s.yaml}</pre>
                    </details>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p>{shown ? "At least one step of this route pages." : "There is no route to watch."}</p>
          )}
          <div className="scroll">
            <table>
              <thead><tr><th>Rule in force</th><th>Alerts last week</th></tr></thead>
              <tbody>
                {Object.entries(result.ruleNoise).map(([id, n]) => <tr key={id}><td>{id}</td><td>{n}</td></tr>)}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      {(result.unread.length > 0 || result.notes.length > 0 || (fresh && result.openRoutes.length > 0)) && (
        <section>
          {result.unread.length > 0 && (
            <>
              <h3>Not evaluated in this change</h3>
              <ul>{result.unread.map((u) => <li key={u}>{u}</li>)}</ul>
            </>
          )}
          {result.notes.length > 0 && (
            <>
              <h3>Not evaluated in the estate</h3>
              <ul>{result.notes.map((u) => <li key={u}>{u}</li>)}</ul>
            </>
          )}
          {fresh && result.openRoutes.length > 0 && (
            <p>Already open before this change: {result.openRoutes.map((o) => `${node(o.start).name} (${o.seen ? "pages" : "silent"})`).join(", ")}.</p>
          )}
        </section>
      )}

      <Comment text={reviewComment(title, result)} />
    </>
  );
}

function Evidence({ hop, estate, change }: { hop: Hop; estate: string; change: string }) {
  const { items, changed } = useMemo(() => {
    const changes = parse(change).items;
    return { items: new Map(apply(parse(estate).items, changes).map((r) => [r.id, r])), changed: new Set(changes.map((r) => r.id)) };
  }, [estate, change]);
  return (
    <div className="evidence">
      <div>
        <h4>What grants it</h4>
        {hop.grants.map((id) => (
          <div key={id}>
            <p>
              <code>{id}</code> {changed.has(id) && <mark>in this change</mark>}
            </p>
            <pre>{items.has(id) ? yaml.dump(items.get(id)!.body, { lineWidth: 90 }) : "A role built into Kubernetes."}</pre>
          </div>
        ))}
      </div>
      <div>
        <h4>What it writes to the log</h4>
        {hop.events.map((e: LogEvent, i) => <pre key={i}>{JSON.stringify(e, null, 2)}</pre>)}
        <p>
          {hop.coverage.status === "fires" && `Pages: ${hop.coverage.ruleIds.join(", ")}.`}
          {hop.coverage.status === "excluded" && `${hop.coverage.ruleIds.join(", ")} reads this log but skips this event.`}
          {hop.coverage.status === "not-collected" && `${hop.coverage.ruleIds.join(", ")} would match, but the log it needs is not collected.`}
          {hop.coverage.status === "unwatched" && "No rule reads an event like this."}
        </p>
      </div>
    </div>
  );
}

/** Works for any change: take one resource out and see what that alone would close or break. */
function LeaveOut({ result, estate, change, needs }: { result: Review; estate: string; change: string; needs: Check[] }) {
  const rows = useMemo(
    () => (result.newRoutes.length ? result.changes.slice(0, 25).map((c) => ({ id: c.id, without: review(estate, change, WEEK, needs, c.id) })) : []),
    [result, estate, change, needs],
  );
  if (!rows.length) return null;
  return (
    <details className="leave">
      <summary>Leave one resource out of the change</summary>
      <div className="scroll">
        <table>
          <thead><tr><th>Without</th><th>New routes</th><th>Stops working</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td>{r.id.replace(/^(k8s|aws)\//, "")}</td>
                <td>{result.newRoutes.length} → {r.without.newRoutes.length}</td>
                <td>{[...r.without.broken, ...r.without.unmet].map((c) => c.label).join("; ") || "nothing"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

function Comment({ text }: { text: string }) {
  const [state, setState] = useState("Copy review comment");
  const copy = () =>
    navigator.clipboard?.writeText(text).then(() => setState("Copied"), () => setState("Select the text and copy it")) ?? setState("Select the text and copy it");
  return (
    <section>
      <h3>Comment for the pull request</h3>
      <textarea readOnly value={text} rows={8} aria-label="Review comment" />
      <button onClick={copy}>{state}</button>
    </section>
  );
}

interface EditorProps {
  start: boolean;
  draft: { estate: string; change: string };
  setDraft: (d: { estate: string; change: string }) => void;
  onReview: () => void;
}

function Editor({ start, draft, setDraft, onReview }: EditorProps) {
  const [opened, setOpened] = useState(start);
  const [problem, setProblem] = useState("");
  const upload = (field: "estate" | "change") => async (files: FileList | null) => {
    const file = files?.[0];
    if (!file) return;
    if (file.size > MAX_CHARS) return setProblem("That file is larger than 300,000 characters.");
    setProblem("");
    setDraft({ ...draft, [field]: await file.text() });
  };
  return (
    <section>
      <details open={opened} onToggle={(e) => setOpened(e.currentTarget.open)}>
        <summary>Edit the change or the estate</summary>
        <p>
          The change takes Kubernetes YAML, <code>pulumi preview --json</code> output, or resources written as below. A resource with the same name replaces the one in the estate;
          add <code>delete: true</code> to remove it. Nothing you paste leaves this browser.
        </p>
        <div className="editors">
          {(["change", "estate"] as const).map((field) => (
            <label key={field}>
              <span>{field === "change" ? "Proposed change" : "Estate as it is today"}</span>
              <textarea rows={18} spellCheck={false} value={draft[field]} onChange={(e) => setDraft({ ...draft, [field]: e.target.value })} />
              <input type="file" accept=".yaml,.yml,.json,.txt" onChange={(e) => upload(field)(e.target.files)} />
            </label>
          ))}
        </div>
        {problem && <p className="error">{problem}</p>}
        <button className="go" onClick={onReview}>Review change</button>
      </details>
    </section>
  );
}
