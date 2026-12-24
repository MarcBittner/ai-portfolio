import { useCallback, useEffect, useRef, useState } from "react";
import {
  add, clock, likelyTime, move, readSaved, report, short, sinceStart, span, without, WORDS,
  type Applied, type Event, type Fix, type Result, type Window,
} from "./lib";
import { Timeline } from "./Timeline";

type Site = { objects: unknown[]; nodes: number; pods: number };
type State = { site: Site | null; window: Window; changes: Applied[]; log: Event[] };
const SAVED = "patch-window";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, init);
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new Error("The server did not answer. Your cluster and changes are still in this tab.");
  }
  const body = await r.json().catch(() => ({ detail: `The server answered ${r.status}.` }));
  if (!r.ok) throw new Error(body.detail);
  return body;
}

const saved = (): State | null => {
  try {
    return readSaved<State>(sessionStorage.getItem(SAVED));
  } catch {
    return null; // storage is switched off in this browser
  }
};

const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });

function Copy({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState("");
  const copy = () => navigator.clipboard?.writeText(text).then(() => setDone("Copied"), () => setDone("Select the text to copy it"))
    ?? setDone("Select the text to copy it");
  return <button onClick={copy} onBlur={() => setDone("")}>{done || label}</button>;
}

function save(name: string, text: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function NumberBox({ value, onSet, label, min = 0, max }: { value: number; onSet: (n: number) => void; label: string; min?: number; max: number }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const set = () => {
    const n = Number(text);
    if (text.trim() === "" || Number.isNaN(n)) return setText(String(value));
    const kept = Math.min(max, Math.max(min, n));
    setText(String(kept));
    if (kept !== value) onSet(kept);
  };
  return <input type="number" aria-label={label} value={text} min={min} max={max} onChange={(e) => setText(e.target.value)}
    onBlur={set} onKeyDown={(e) => e.key === "Enter" && set()} />;
}

export function App() {
  const [state, setState] = useState<State | null>(saved);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState<"now" | "plan">("now");
  const [selected, setSelected] = useState("");
  const [loading, setLoading] = useState(false);
  const [command, setCommand] = useState("");
  const running = useRef<AbortController>();

  const reset = useCallback(async () => {
    try {
      const s = await call<{ request: Window }>("/api/sample");
      setView("now");
      setSelected("");
      setLoading(false);
      setState({ site: null, window: s.request, changes: [], log: [] });
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    call<{ command: string }>("/api/sample").then((s) => setCommand(s.command), () => undefined);
    if (!saved()) void reset();
  }, [reset]);

  useEffect(() => {
    if (!state) return;
    try {
      sessionStorage.setItem(SAVED, JSON.stringify(state));
    } catch {
      // A very large dump may not fit. The page still holds it, but a reload must not bring back older data.
      try { sessionStorage.removeItem(SAVED); } catch { /* storage is switched off */ }
    }
    running.current?.abort();
    const mine = (running.current = new AbortController());
    setBusy(true);
    call<Result>("/api/rehearse", {
      method: "POST", signal: mine.signal, headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ objects: state.site?.objects ?? null,
        request: { ...state.window, ops: state.changes.flatMap((c) => c.ops), progress: state.log } }),
    }).then((r) => {
      setResult(r);
      setError("");
      setBusy(false);
    }, (e: Error) => {
      if (e.name === "AbortError") return;
      setError(e.message);
      setBusy(false);
    });
  }, [state]);

  if (!state || !result) {
    return <main><p className="alert" role="status">{error || "Rehearsing the window..."}</p>
      {error && <button onClick={() => { sessionStorage.removeItem(SAVED); void reset(); }}>Reset sample data</button>}</main>;
  }

  const { window: w, changes, log } = state;
  const during = log.length > 0;
  const set = (part: Partial<State>) => setState({ ...state, ...part });
  const setWindow = (part: Partial<Window>) => set({ window: { ...w, ...part } });
  const apply = (f: Fix) => set({ changes: add(changes, f) });
  const same = result.safe.length === result.steps.filter((s) => !s.done).length && !result.problems.length;
  const open = result.plan.filter((s) => !s.done);
  const planned = view === "plan" || same;
  const steps = planned ? result.plan : result.steps;
  const firstBad = steps.find((s) => !s.done && s.state !== "patched");
  const node = steps.some((s) => s.node === selected) ? selected : (firstBad ?? steps.at(-1))?.node ?? "";
  const detail = steps.find((s) => s.node === node);
  const reorder = (by: -1 | 1) => set({ window: { ...w, order: move(result.order, node, by) }, changes: without(changes, (o) => o.op === "order") });

  const follow = (id: string) => {
    // Losing the last node of the night would change nothing, so start from one in the middle.
    if (id === "during" && !selected) setSelected(open[(open.length - 1) >> 1].node);
    setTimeout(() => jump(id), 50);
  };
  const next = during ? ["runbook", "Read the new runbook"]
    : result.problems.length ? ["holds", result.held.length === 1 ? "See what holds this node back, and fix it" : "See what holds these nodes back, and fix it"]
      : open.length ? ["during", "Now rehearse losing a node"] : null;

  return (
    <main>
      <header>
        <div>
          <h1>Patch window rehearsal</h1>
          <p className="what">For the engineer who patches a control room's Kubernetes cluster at night. It plays every drain and reboot
            in advance and shows which node would hang, which service would go down, and what to change first.</p>
          <p>{state.site ? `Your cluster: ${state.site.nodes} nodes and ${state.site.pods} pods. Each service may pause 5 min until you set its agreed pause below.`
            : "Sample: the invented grid control cluster of a distribution utility, 8 nodes."}</p>
        </div>
        <div className="buttons">
          <button onClick={() => setLoading(!loading)} aria-expanded={loading}>Load your own cluster</button>
          <button onClick={() => void reset()}>Reset sample data</button>
        </div>
      </header>

      {loading && <Load command={command} onLoad={(site) => {
        setLoading(false);
        setView("now");
        setSelected("");
        setState({ site, window: { ...w, order: [], agreed: {}, default_agreed: 5 }, changes: [], log: [] });
      }} />}

      {error && <p className="alert" role="alert">{error} The answer below is from before this change. <button onClick={() => set({})}>Try again</button>{during && <> <button onClick={() => set({ log: log.slice(0, -1) })}>Undo the last report</button></>}</p>}

      <section className={`verdict ${result.verdict.level}`} aria-live="polite" aria-busy={busy}>
        <h2>{result.verdict.headline}</h2>
        <p>{result.verdict.detail}</p>
        {next && <button onClick={() => follow(next[0])}>{next[1]}</button>}
        <p className="muted">{result.placements > 1
          ? `Rehearsed with ${result.placements} different pod placements. A node counts as safe only if it passes in all of them.`
          : "A cluster this size was rehearsed with one pod placement only. Run it locally for more certainty."}</p>
      </section>

      <section className="settings" aria-label="Window">
        <label>Window opens <input type="time" value={w.start} onChange={(e) => e.target.value && setWindow({ start: e.target.value })} /></label>
        <label>closes <input type="time" value={w.end} onChange={(e) => e.target.value && setWindow({ end: e.target.value })} /></label>
        <label>Patch and reboot <NumberBox label="Patch and reboot minutes" value={w.patch_min} min={1} max={240} onSet={(n) => setWindow({ patch_min: n })} /> min a node</label>
        <label>Keep free <NumberBox label="Recovery reserve minutes" value={w.reserve_min} max={600} onSet={(n) => setWindow({ reserve_min: n })} /> min for recovery</label>
        <label>Drain timeout <NumberBox label="Drain timeout minutes" value={w.timeout_min} min={1} max={120} onSet={(n) => setWindow({ timeout_min: n })} /> min</label>
      </section>

      {changes.length > 0 && (
        <ul className="changes" aria-label="Changes in this rehearsal">
          {changes.map((c, i) => <li key={i}>{c.label}
            <button disabled={during} title={during ? "Clear the window log first" : "Take this change back"} aria-label={`Remove: ${c.label}`}
              onClick={() => set({ changes: changes.filter((_, j) => j !== i) })}>✕</button></li>)}
        </ul>
      )}

      <section>
        <div className="bar-head">
          <h3>{planned ? "Tonight's safe plan" : "If you start as it is"}</h3>
          {!same && <div className="switch">
            <button aria-pressed={view === "now"} onClick={() => setView("now")}>If you start as it is</button>
            <button aria-pressed={view === "plan"} onClick={() => setView("plan")}>Tonight's safe plan</button>
          </div>}
        </div>
        <Timeline result={result} steps={steps} start={w.start} selected={node} onSelect={setSelected} asPlanned={planned && !same} />
        <ul className="legend">
          <li><i className="drain" />drain</li><li><i className="patch" />patch and reboot</li><li><i className="settle" />services catch up</li>
          <li><i className="hang" />hangs or lost</li><li><i className="low" />fewer copies</li><li><i className="down" />no copy, agreed</li>
          <li><i className="down over" />no copy, too long</li>
        </ul>
      </section>

      <div className="columns">
        <section>
          <h3 id="holds">{result.problems.length ? "What holds nodes back" : "Nothing holds a node back"}</h3>
          {result.problems.length > 0 && <p className="muted">{result.safe.length} of {result.safe.length + result.held.length} {during ? "remaining nodes" : "nodes"} are safe with the changes made so far.</p>}
          {!result.problems.length && <p>Every drain ends, every pause stays within what was agreed, and the last node is done before the latest finish.</p>}
          {result.problems.map((p) => (
            <article key={p.kind + p.object} className="problem">
              <h4>{short(p.object)} <span>holds {p.nodes.join(", ")}{p.seen < p.of ? ` in ${p.seen} of ${p.of} placements` : ""}</span></h4>
              <p>{p.why}</p>
              {p.refusal && !p.why.includes(p.refusal) && <code>{p.refusal}</code>}
              {p.fixes.map((f) => (
                <div className="fix" key={f.label}>
                  <button className="primary" disabled={busy} onClick={() => apply(f)}>{f.label}</button>
                  <p><b>{f.then}</b> {f.check}</p>
                </div>
              ))}
              {p.tried.map((t) => <p className="tried" key={t.label}>Rehearsed, does not help: {t.label.charAt(0).toLowerCase() + t.label.slice(1)}. {t.why}</p>)}
              {p.untried && <p className="tried">There was no time to rehearse every change for this one. Settle another problem first and it is tried again.</p>}
              {!p.fixes.length && !p.untried && !during && <p className="tried">{p.kind === "slow_stop" ? "The drain timeout is at the top of the page." : p.kind === "late" ? "Lengthen the window, shorten the recovery time, or leave the node for another night."
                  : "No single change frees it. Leave the node out tonight."}</p>}
            </article>
          ))}
          {during && result.problems.length > 0 && <p className="tried">Leave these nodes for another night{result.lost.length ? ", or get the lost node back first" : ""}.</p>}
        </section>

        <section>
          <h3>{node}</h3>
          {detail && <>
            <p>{detail.done === "lost" ? `Declared lost at ${clock(w.start, detail.settled)}.`
              : detail.back === null ? `${WORDS[detail.state]} at ${clock(w.start, detail.start)}.`
                : `Drained ${clock(w.start, detail.start)}, back ${clock(w.start, detail.back)}, services level ${clock(w.start, detail.settled)}.`}
              {detail.latest !== null && <> Do not start it after <b>{clock(w.start, detail.latest)}</b>.</>}</p>
            {!during && <div className="buttons">
              <button disabled={result.order[0] === node} onClick={() => reorder(-1)}>Drain earlier</button>
              <button disabled={result.order.at(-1) === node} onClick={() => reorder(1)}>Drain later</button>
            </div>}
            <ol className="log">{detail.log.map((l, i) => <li key={i} className={l.level}><time>{l.at}</time><span>{l.text}</span></li>)}</ol>
          </>}
          <During key={`${node} ${result.now} ${log.length} ${result.safe}`} start={w.start} result={result} log={log} selected={node} busy={busy}
            onClear={() => { setView("now"); set({ log: [] }); }}
            onReport={(next) => { setView("plan"); setSelected(next.at(-1)!.node); set({ log: next }); window.scrollTo({ top: 0 }); }} />
        </section>
      </div>

      <section>
        <h3>Services and the pause each may have</h3>
        <p className="muted">Minutes without a running copy, all moves of the night added up, in the worst placement. The timeline shows one placement, so it can show less.</p>
        <div className="scroll"><table className="services">
          <thead><tr><th>Service</th><th>Copies ready</th><th>Budget</th><th>Longest pause as it is</th><th>Longest pause in the safe plan</th><th>Agreed pause, min</th></tr></thead>
          <tbody>{result.services.map((s) => (
            <tr key={s.id}>
              <td><b>{short(s.id)}</b> <span className="muted">{s.id.split("/")[0]}</span></td>
              <td data-label="Ready">{s.ready} of {s.copies}</td><td data-label="Budget">{s.budget ?? "none"}</td>
              <td data-label="Pause as it is" className={!s.stopped && s.worst > s.agreed * 60 ? "bad" : ""}>{s.stopped ? "stopped" : s.worst ? span(s.worst) : "0"}</td>
              <td data-label="Safe plan">{s.stopped ? "stopped" : s.plan_down ? span(s.plan_down) : "0"}</td>
              <td data-label="Agreed min"><NumberBox label={`Agreed pause for ${short(s.id)}`} value={s.agreed} max={1440} onSet={(n) => set({
                window: { ...w, agreed: { ...w.agreed, [s.id]: n } }, changes: without(changes, (o) => o.op === "agree" && o.id === s.id) })} /></td>
            </tr>))}</tbody>
        </table></div>
        {result.notes.length > 0 && <ul className="notes">{result.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
      </section>

      <div className="columns">
        <section>
          <div className="bar-head"><h3 id="runbook">Runbook for the safe plan</h3><div className="buttons">
            <Copy text={result.runbook} label="Copy runbook" />
            <button onClick={() => save("patch-window-runbook.txt", result.runbook)}>Download</button></div></div>
          <pre tabIndex={0}>{result.runbook}</pre>
        </section>
        <section>
          <div className="bar-head"><h3>Message to the control room</h3><Copy text={result.notice} label="Copy message" /></div>
          <pre className="prose" tabIndex={0}>{result.notice}</pre>
        </section>
      </div>
    </main>
  );
}

function During({ start, result, log, selected, busy, onReport, onClear }: {
  start: string; result: Result; log: Event[]; selected: string; busy: boolean; onReport: (log: Event[]) => void; onClear: () => void;
}) {
  const open = result.plan.filter((s) => !s.done).map((s) => s.node);
  const choices = [...result.lost.map((n) => `${n} returned`), ...open.flatMap((n) => [`${n} lost`, `${n} back`])];
  const [choice, setChoice] = useState(!result.lost.length && open.includes(selected) ? `${selected} lost` : choices[0] ?? "");
  const [node, event] = choice.split(" ") as [string, Event["event"]];
  const [time, setTime] = useState(choice ? likelyTime(start, result, node, event) : start);
  const pick = (c: string) => {
    const [n, e] = c.split(" ") as [string, Event["event"]];
    setChoice(c);
    setTime(likelyTime(start, result, n, e));
  };
  const words = { lost: "did not come back, given up at", back: "is back at", returned: "came back after all, at" };
  return (
    <div className="during" id="during">
      <h4>During the window</h4>
      <p>A server did not come back after its reboot? Report it and get a new plan for the rest of the night.</p>
      {log.filter((e) => e.at !== undefined).map((e, i) => <p key={i}>{e.node} {words[e.event]} {clock(start, e.at! * 60)}</p>)}
      {choices.length > 0 && <div className="buttons">
        <select aria-label="What happened" value={choice} onChange={(e) => pick(e.target.value)}>
          {choices.map((c) => <option key={c} value={c}>{c.split(" ")[0]} {words[c.split(" ")[1] as Event["event"]]}</option>)}
        </select>
        <input type="time" aria-label="Time" value={time} onChange={(e) => setTime(e.target.value)} />
        <button className="primary" disabled={!time || busy} onClick={() => onReport(report(log, result.plan, node, event, sinceStart(start, time)))}>Report and replan</button>
      </div>}
      <p className="muted">Planned nodes before the one you report count as done on time.</p>
      {log.length > 0 && <button onClick={onClear}>Clear the window log</button>}
    </div>
  );
}

function Load({ command, onLoad }: { command: string; onLoad: (s: Site) => void }) {
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const load = async (body: string) => {
    setBusy(true);
    setError("");
    try {
      onLoad(await call<Site>("/api/import", { method: "POST", body, headers: { "Content-Type": "text/plain" } }));
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };
  return (
    <section className="load">
      <h3>Load your own cluster</h3>
      <p>Run this with read access, then paste or choose the output. <Copy text={command} label="Copy command" /></p>
      <code>{command}</code>
      <textarea aria-label="kubectl output" rows={7} value={text} onChange={(e) => setText(e.target.value)} placeholder="apiVersion: v1&#10;kind: List&#10;items: ..." />
      <div className="buttons">
        <button className="primary" disabled={!text.trim() || busy} onClick={() => void load(text)}>{busy ? "Reading..." : "Load cluster"}</button>
        <input type="file" aria-label="Dump file" accept=".yaml,.yml,.json,.txt" onChange={async (e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (file) void load(await file.text());
        }} />
        <a href="/api/sample.yaml">Download the sample dump</a>
      </div>
      {error && <p className="alert" role="alert">{error}</p>}
      <p className="muted">The server reads it in memory, drops images, commands and environment values, and stores nothing. The reduced copy stays in this browser tab.</p>
    </section>
  );
}
