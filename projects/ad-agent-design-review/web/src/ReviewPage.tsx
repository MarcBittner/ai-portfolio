import { useEffect, useRef, useState } from "react";
import { api, type Change, Refused } from "./api";
import Diagram from "./Diagram";
import type { Placement, Replay, Review, Settings, Start } from "./types";
import { count, LIMIT_KEYS, LIMITS, overLimit, roomFor, slug, sum, usd, verdict } from "./view";

type Props = {
  start: Start; text: string; review: Review; settings: Settings; busy: boolean;
  onChange: (c: Change) => Promise<void>; onText: (text: string) => Promise<string[]>; onNew: (text: string) => Promise<string[]>;
};

function NumberField({ value, step, label, onCommit }: { value: number; step: number; label: string; onCommit: (n: number) => Promise<void> }) {
  const [draft, setDraft] = useState(String(value));
  const real = useRef(value);
  real.current = value;
  useEffect(() => setDraft(String(value)), [value]);
  const commit = async () => {
    const n = Number(draft);
    if (draft.trim() === "" || !Number.isFinite(n) || n < 0) setDraft(String(value));
    else if (n !== value) {
      await onCommit(n);
      setDraft(String(real.current)); // a refused or capped number must not stay on the screen
    }
  };
  return <input type="number" min={0} step={step} aria-label={label} value={draft} onChange={(e) => setDraft(e.target.value)}
    onBlur={() => void commit()} onKeyDown={(e) => e.key === "Enter" && void commit()} />;
}

export { NumberField };

export default function ReviewPage({ start, text, review: r, settings, busy, onChange, onText, onNew }: Props) {
  const [picked, setPicked] = useState(0);
  const [replay, setReplay] = useState<Replay | null>(null);
  const [error, setError] = useState<string[]>([]);
  useEffect(() => { setPicked(0); setReplay(null); setError([]); }, [text]);
  const finding = r.findings[Math.min(picked, r.findings.length - 1)];
  const v = verdict(r);
  const a = r.advice;
  const name = (p: Placement) => start.controls[p.use]?.title ?? p.use;

  const attempt = async (work: () => Promise<void>) => {
    setError([]);
    try { await work(); } catch (e) { setError(e instanceof Refused ? e.problems : ["Something went wrong. Try again."]); }
  };
  const shown = useRef(text);
  shown.current = text;
  const attackPanel = useRef<HTMLElement>(null);
  const attack = () => attempt(async () => {
    const result = await api.replay(text);
    if (shown.current !== text) return;
    setReplay(result);
    setTimeout(() => attackPanel.current?.scrollIntoView({ block: "nearest" }));
  });
  const fix = async () => {
    await onChange({ add: a.adds, remove: a.removes });
    window.scrollTo(0, 0);
  };
  const download = () => attempt(async () => {
    const url = URL.createObjectURL(new Blob([await api.record(text, settings)], { type: "text/markdown" }));
    const link = Object.assign(document.createElement("a"), { href: url, download: `${slug(r.name)}-decision.md` });
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  return (
    <>
      <section className={`verdict ${r.state}`} aria-live="polite">
        <h1>{r.name}: {v.word}</h1>
        <p>{v.line}</p>
        <p className="quiet">{r.goal ? `${r.goal}. ` : ""}Used by {r.asks === "staff" ? "staff" : `${r.asks}s`}, {r.runs_per_day.toLocaleString("en-US")} runs a day, data in the {r.data_region.toUpperCase()}.</p>
        <div className="row"><button className="primary" onClick={attack}>Run the attack</button>
          {a.state === "fix" && <><button disabled={busy} onClick={fix}>Apply this fix</button><span className="quiet">{[a.adds.length ? `Adds ${count(a.adds.length, "control")}` : "", a.removes.length ? `takes out ${a.removes.length}` : ""].filter(Boolean).join(", ").replace(/^t/, "T")}. {a.first_year_usd < 0 ? `Saves ${usd(-a.first_year_usd)}` : usd(a.first_year_usd)} in the first year.</span></>}</div>
      </section>
      {error.length > 0 && <ul className="problems" role="alert">{error.map((e) => <li key={e}>{e}</li>)}</ul>}

      <div className="split paths">
        <section className="panel">
          <h2>How data moves through the agent</h2>
          <Diagram review={r} path={finding?.path ?? []} controls={start.controls} />
          <p className="hint">Slide the drawing sideways to see the rest.</p>
          {!finding && <p className="why">Nothing that belongs to someone else reaches a reader, and no outside text reaches an action unchecked.</p>}
        </section>
        <section className="panel">
          <h2>{r.findings.length ? count(r.findings.length, "open path") : "No open path"}</h2>
          <ol className="findings">
            {r.findings.map((f, i) => (
              <li key={`${f.rule}${f.origin}${f.sink}`}>
                <button aria-pressed={f === finding} onClick={() => setPicked(i)}><span>{f.rule_title}</span>{f.title}</button>
                {f === finding && <p className="why"><strong>{f.path.join(" → ")}</strong> {f.why}</p>}
              </li>
            ))}
          </ol>
          {r.weak.length > 0 && <>
            <h3>In the design, but closes nothing</h3>
            <ul className="plain">{r.weak.map((w) => <li key={w.at + w.use}><strong>{w.title}</strong> at {w.at}. {w.why}</li>)}</ul>
          </>}
          {[...r.unknown, ...r.assumed, ...r.ignored.map((w) => `${w.title} at ${w.at} has no effect. ${w.why}`)].length > 0 && <>
            <h3>Assumed</h3>
            <ul className="plain">{[...r.unknown, ...r.assumed, ...r.ignored.map((w) => `${w.title} at ${w.at} has no effect. ${w.why}`)].map((x) => <li key={x}>{x}</li>)}</ul>
          </>}
        </section>
      </div>

      <div className="split even">
        <section className="panel">
          <h2>{a.state === "ready" ? (r.placed.length ? "Controls in place" : "Nothing to fix") : a.state === "fix" ? "Cheapest fix that fits the limits" : a.state === "limits" ? "No fix fits these limits" : "No control can close this"}</h2>
          {a.state === "fix" && <>
            <ul className="fix">
              {a.adds.map((p) => <li key={p.at + p.use}><div><strong>{name(p)}</strong> at {p.at}<br /><span>{start.controls[p.use].does}.</span></div></li>)}
              {a.removes.map((p) => <li key={p.at + p.use}><div><strong>Take out: {name(p)}</strong> at {p.at}<br /><span>A cheaper set does the same.</span></div></li>)}
            </ul>
            <p>{a.first_year_usd < 0 ? `Saves ${usd(-a.first_year_usd)}` : `Costs ${usd(a.first_year_usd)}`} in the first year. {a.parts && sum(a.parts, start.figures.week_usd)}{r.placed.length > 0 && " Controls already in place stay where they fit."}</p>
            <button className="primary" disabled={busy} onClick={fix}>Apply this fix</button>
          </>}
          {a.state === "limits" && <>
            <p>Every set of controls that closes all paths breaks a limit. {a.nearest.length ? "Change one of these, with the others as they are:" : "Moving one limit is not enough."}</p>
            <ul className="fix">{a.nearest.map((n) => (
              <li key={n.limit}><div><strong>{LIMITS[n.limit].label}: {LIMITS[n.limit].show(n.needs)}</strong><br /><span>Now {LIMITS[n.limit].show(n.now)}. Then this fits: {n.controls.map((p) => `${name(p)} at ${p.at}`).join(", ")}.</span></div>
                <button disabled={busy} onClick={() => onChange({ limits: { [n.limit]: roomFor(n.needs) } })}>Raise it</button></li>))}
              {a.together && <li><div>{LIMIT_KEYS.filter((k) => a.together!.needs[k] !== undefined).map((k) => <strong key={k}>{LIMITS[k].label}: {LIMITS[k].show(a.together!.needs[k]!)}<br /></strong>)}
                <span>Then this fits: {a.together.controls.map((p) => `${name(p)} at ${p.at}`).join(", ")}.</span></div>
                <button disabled={busy} onClick={() => onChange({ limits: Object.fromEntries(Object.entries(a.together!.needs).map(([k, v]) => [k, roomFor(v)])) })}>Raise them</button></li>}
            </ul>
          </>}
          {a.state === "stuck" && <ul className="fix">{a.stuck.map((s) => <li key={s.origin + s.sink}><div><strong>{s.title}</strong><br /><span>{s.advice}</span></div></li>)}</ul>}
          {a.state !== "ready" && r.placed.length > 0 && <h3>Already in place</h3>}
          {r.placed.length > 0 && <ul className="fix">{r.placed.map((p) => (
            <li key={p.at + p.use}><div><strong>{name(p)}</strong> at {p.at}<br /><span>Still open: {start.controls[p.use].leaves}</span></div>
              <button disabled={busy} onClick={() => onChange({ remove: [p] })} aria-label={`Take out ${name(p)} at ${p.at}`}>Take out</button></li>))}</ul>}
          {a.options.length > 0 && <>
            <h3>Why not something else</h3>
            <ul className="fix">{a.options.map((o) => (
              <li key={o.at + o.use}><div><strong>{name(o)}</strong> at {o.at}<br /><span>{o.why}</span></div>
                {!o.why.includes("must_have") && <button disabled={busy} onClick={() => onChange({ add: [o] })} aria-label={`Add ${name(o)} at ${o.at}`}>Add anyway</button>}</li>))}</ul>
          </>}
          <h3>Limits</h3>
          <div className="scroll"><table>
            <thead><tr><th /><th>Now</th>{a.after && <th>With the fix</th>}<th>Allowed</th></tr></thead>
            <tbody>{LIMIT_KEYS.map((k) => (
              <tr key={k}><th>{LIMITS[k].label}</th>
                <td className={overLimit(r.metrics[k], r.limits, k) ? "bad" : ""}>{LIMITS[k].show(r.metrics[k])}</td>
                {a.after && <td>{LIMITS[k].show(a.after[k])}</td>}
                <td><NumberField label={`Allowed: ${LIMITS[k].label}`} value={r.limits[k]} step={LIMITS[k].step} onCommit={(n) => onChange({ limits: { [k]: n } })} /></td></tr>))}
            </tbody>
          </table></div>
          <Figures start={start} review={r} />
        </section>

        <section className="panel" ref={attackPanel}>
          <h2>Attack it</h2>
          <p>Planted prices and hidden orders run through this design. The stand-in model copies all it reads and obeys every order, so only the controls can stop it. No real model is called.</p>
          <div className="row"><button className="primary" onClick={attack}>Run the attack</button>
            <button onClick={download}>Download decision record</button></div>
          {replay && <div aria-live="polite">
            <h3 className={replay.count ? "bad" : "good"}>{replay.count ? count(replay.count, "breach", "breaches") : "No breach"}</h3>
            <p className="quiet">{replay.caller === "staff" ? "Staff ask." : `${replay.caller} asks. Another ${r.asks} used the agent before.`}{replay.count > 0 && " One line for each price, order or slip that got through, so there can be more lines than open paths."}</p><ol className="log">{replay.events.map((e, i) => (
              <li key={i} className={e.breach ? "breach" : e.stopped ? "stopped" : ""}><b>{e.step}</b> {e.text}</li>))}</ol>
          </div>}
        </section>
      </div>

      <FilePanel start={start} text={text} onText={onText} onNew={onNew} />
    </>
  );
}

function Figures({ start, review: r }: { start: Start; review: Review }) {
  const f = start.figures;
  return (
    <details>
      <summary>The figures behind this</summary>
      <p>All are invented for this demo. A build week costs {usd(f.week_usd)}, and connecting a control to one step takes {f.attach_weeks} weeks. A reviewer costs {usd(f.reviewer_usd_hour)} an hour and needs {f.review_minutes} minutes for each call. A month has 30 days.</p>
      <div className="scroll"><table>
        <thead><tr><th>Model</th><th>$ per million tokens in</th><th>out</th><th>ms</th></tr></thead>
        <tbody>{f.models.map((m) => <tr key={m.name}><th>{m.name}</th><td>{m.usd_in}</td><td>{m.usd_out}</td><td>{m.ms}</td></tr>)}</tbody>
      </table></div>
      <p>A model kept in one region costs {Math.round((f.pinned_price - 1) * 100)}% more and takes {f.pinned_ms} ms longer.</p>
      <p>Slowest time of each step (95th percentile), controls included: {r.steps.map((s) => `${s.id} ${s.ms.toLocaleString("en-US")} ms`).join(", ")}. The slowest path adds up the steps that wait for each other.</p>
    </details>
  );
}

function FilePanel({ start, text, onText, onNew }: Pick<Props, "start" | "text" | "onText" | "onNew">) {
  const [draft, setDraft] = useState(text);
  const [notes, setNotes] = useState(start.notes);
  const [problems, setProblems] = useState<string[]>([]);
  const [said, setSaid] = useState<{ who: string; notices: string[] } | null>(null);
  const [waiting, setWaiting] = useState(false);
  useEffect(() => { setDraft(text); setProblems([]); }, [text]);

  const check = async () => {
    const wrong = await onText(draft);
    setProblems(wrong);
    if (!wrong.length) window.scrollTo(0, 0);
  };
  const write = async () => {
    setWaiting(true);
    setSaid(null);
    try {
      const d = await api.draft(notes);
      const wrong = d.text ? await onNew(d.text) : [];
      const added = d.text && !wrong.length ? ["Added as a design of its own, and opened at the top of the page."] : [];
      setSaid({ who: d.source === "model" ? `Read by a language model (${d.label}), checked by code.` : "Read by fixed rules. No language model was used.", notices: [...wrong, ...added, ...d.notices] });
    } catch (e) {
      setSaid({ who: "", notices: e instanceof Refused ? e.problems : ["Something went wrong. Try again."] });
    }
    setWaiting(false);
  };
  return (
    <div className="split even">
      <section className="panel">
        <h2>Design file</h2>
        <p>Edit it or paste your own. A source or action that is not in the catalogue is treated as the worst case.</p>
        <textarea aria-label="Design file" spellCheck={false} rows={20} value={draft} onChange={(e) => setDraft(e.target.value)} />
        {problems.length > 0 && <ul className="problems" role="alert">{problems.map((p) => <li key={p}>{p}</li>)}</ul>}
        <div className="row"><button className="primary" onClick={check}>Check this design</button>
          <button disabled={draft === text} onClick={() => { setDraft(text); setProblems([]); }}>Undo my edits</button></div>
      </section>
      <section className="panel">
        <h2>Start from a team's notes</h2>
        <p>Paste what a product team wrote. It becomes a design file of its own, with the words each step came from.</p>
        <textarea aria-label="Notes" className="prose" rows={9} maxLength={6000} value={notes} onChange={(e) => setNotes(e.target.value)} />
        <div className="row"><button className="primary" disabled={waiting || !notes.trim()} onClick={write}>{waiting ? "Reading the notes" : "Draft a design"}</button></div>
        {said && <div aria-live="polite">{said.who && <p><strong>{said.who}</strong></p>}<ul className="plain">{said.notices.map((n) => <li key={n}>{n}</li>)}</ul></div>}
      </section>
    </div>
  );
}
