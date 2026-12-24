import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { SignalChart } from "./SignalChart";
import { save } from "./Field";
import type { Board, Chart, Own, Result, Service, Suggestion } from "./types";
import { count, nextUp, outcome, verdict, withMonitor } from "./view";

export function ServiceView({ service, result, board, own, model, busy, shipped, onChange }: {
  service: Service; result: Result; board: Board; own: Own | null; model: boolean; busy: boolean; shipped?: string;
  onChange: (terraform: string) => Promise<boolean>;
}) {
  const [text, setText] = useState(service.terraform);
  const [picked, setPicked] = useState(() => (result.incidents.find((i) => i.status !== "paged") ?? result.incidents[0])?.id ?? "");
  const [monitor, setMonitor] = useState("");
  const [chart, setChart] = useState<Chart | null>(null);
  const [trouble, setTrouble] = useState("");
  const [asking, setAsking] = useState(false);
  const [idea, setIdea] = useState<Suggestion | null>(null);
  const [added, setAdded] = useState("");
  const area = useRef<HTMLTextAreaElement>(null);
  const gutter = useRef<HTMLPreElement>(null);
  const ask = useRef(0);

  const incident = result.incidents.find((i) => i.id === picked);
  const names = incident?.monitors.map((m) => m.key) ?? [];
  const shown = names.includes(monitor) ? monitor : (incident?.monitors.find((m) => m.minutes !== null)?.key ?? names[0] ?? "");
  const dirty = text !== service.terraform;
  const v = verdict(board, result);

  useEffect(() => {
    setChart(null);
    if (!picked || !shown) return;
    let live = true;
    api.chart(service, own, picked, shown).then((c) => { if (live) { setChart(c); setTrouble(""); } },
      (e: Error) => live && setTrouble(e.message));
    return () => { live = false; };
  }, [service, own, picked, shown]);

  const pick = (id: string) => { setPicked(id); setMonitor(""); setIdea(null); setAdded(""); setAsking(false); ask.current++; };
  const suggest = async () => {
    const mine = ++ask.current;
    setAsking(true); setIdea(null); setAdded(""); setTrouble("");
    try {
      const s = await api.suggest({ ...service, terraform: text }, own, picked);
      if (mine === ask.current) setIdea(s);
    } catch (e) {
      if (mine === ask.current) setTrouble((e as Error).message);
    } finally {
      if (mine === ask.current) setAsking(false);
    }
  };
  const use = async (s: Suggestion) => {
    const next = withMonitor(text, s.terraform);
    setText(next);
    if (await onChange(next)) {
      setMonitor(/"datadog_monitor" "([^"]+)"/.exec(s.terraform)?.[1] ?? "");
      setIdea(null);
      setAdded(picked);
    }
  };
  const still = result.incidents.find((i) => i.status !== "paged");
  const jump = (line: number) => {
    const el = area.current!;
    const at = text.split("\n").slice(0, line - 1).join("\n").length + (line > 1 ? 1 : 0);
    el.focus();
    el.setSelectionRange(at, at + (text.split("\n")[line - 1]?.length ?? 0));
    el.scrollTop = (line - 3) * 19;
  };

  return (
    <>
      <a href="#" className="back">Back to the board</a>
      <section className={`lead service ${dirty ? "stale" : ""}`}>
        <h1>{service.name} <span className={`tag ${v.tone}`}>{v.label}</span></h1>
        <p className="sub">{service.about}{service.about && ". "}Tier {service.tier}: somebody must be paged within {result.limit} minutes
          {service.tier === 3 && " of working time"}.</p>
        {result.blockers.length > 0 ? (
          <ul className="blockers">
            {result.blockers.map((b) => (
              <li key={b.text}><b>{b.kind}:</b> {b.text} {b.line && <button className="link" onClick={() => jump(b.line!)}>Line {b.line}</button>}</li>
            ))}
          </ul>
        ) : <p>{v.why} {count(result.false_pages, "false page", "false pages")}, {count(result.nights.length, "night", "nights")} with a page.</p>}
        {dirty && <p className="hint">You changed the file. This verdict is still for the old one.</p>}
      </section>

      <div className="columns">
        <section>
          <h2>Incidents, replayed with this file</h2>
          {result.incidents.length === 0 && <p>No incident of this service is on record, so the replay proves nothing about it.</p>}
          <ul className="incidents">
            {result.incidents.map((i) => (
              <li key={i.id}>
                <button aria-pressed={i.id === picked} onClick={() => pick(i.id)}>
                  <span className={`state ${i.status}`}>{i.status === "paged" ? "✓" : "✕"} {outcome(i, result.limit)}</span>
                  <b>{i.id}</b> {i.summary}
                  <small>{i.when}, lasted {i.lasted} min. On record: reported by {i.reported_by} after {i.phone_minutes} min.</small>
                </button>
              </li>
            ))}
          </ul>
          {incident && (
            <>
              <h3>What each monitor did during {incident.id}</h3>
              <ul className="monitors">
                {incident.monitors.map((m) => (
                  <li key={m.key}><label><input type="radio" name="monitor" checked={m.key === shown} onChange={() => setMonitor(m.key)} />
                    <span><code>{m.key}</code> {m.why.replace(/\.$/, "")}.</span></label></li>
                ))}
                {incident.monitors.length === 0 && <li>No monitor in this file can be replayed.</li>}
              </ul>
              {chart && <SignalChart chart={chart} name={shown} />}
              {trouble && <p className="error" role="alert">{trouble}</p>}
              {incident.status === "paged" ? !added && <p className="hint">This incident pages in time. It needs no new monitor.</p> : <div className="actions">
                <button className="main" onClick={suggest} disabled={asking || busy}>{asking ? (model ? "Asking the model…" : "Replaying candidates…") : "Suggest a monitor"}</button>
                <small>{model ? "A language model writes it, and the replay checks it." : "No model is connected here. A rule writes it, and the replay checks it."}</small>
              </div>}
              {added && !dirty && (
                <p className="idea" role="status">Added to the file and replayed: {added} {incident.status === "paged" ? `now pages after ${incident.minutes} min` : "still pages nobody in time"}.{" "}
                  {still ? <button className="link" onClick={() => pick(still.id)}>{nextUp(still.id)}</button>
                    : result.ready ? <a href="#">Every incident pages in time. See the new plan</a> : "The points at the top of the page are still open."}</p>
              )}
              {idea && <Idea idea={idea} busy={busy} onUse={() => use(idea)} />}
            </>
          )}
        </section>

        <section className="file">
          <h2>{service.name}.tf</h2>
          <div className="editor">
            <pre ref={gutter} aria-hidden="true">{text.split("\n").map((_, n) => n + 1).join("\n")}</pre>
            <textarea ref={area} aria-label={`Terraform of ${service.name}`} spellCheck={false} wrap="off" value={text}
              onChange={(e) => setText(e.target.value)} onScroll={(e) => { gutter.current!.scrollTop = e.currentTarget.scrollTop; }} />
          </div>
          <div className="actions">
            <button className="main" disabled={busy || !dirty} onClick={() => onChange(text)}>{busy ? "Replaying…" : "Replay this file"}</button>
            {shipped !== undefined && !own && <button className="quiet" disabled={busy || (text === shipped && !dirty)}
              onClick={() => { setText(shipped); void onChange(shipped); }}>Undo my changes</button>}
            <button className="quiet" onClick={() => save(`${service.name}.tf`, text)}>Download file</button>
          </div>
          {result.notes.length > 0 && (
            <><h3>What the replay cannot prove</h3><ul className="notes">{result.notes.map((n) => <li key={n}>{n}</li>)}</ul></>
          )}
        </section>
      </div>
    </>
  );
}

function Idea({ idea, busy, onUse }: { idea: Suggestion; busy: boolean; onUse: () => void }) {
  const { trial } = idea;
  return (
    <div className="idea" role="status">
      <p><b>{idea.source === "rules" ? "Written by a rule, not by a model" : `Written by ${idea.source}`}</b></p>
      <p>{idea.why}</p>
      {idea.rejected.map((r, n) => <p key={n} className="hint">Model answer not used: {r}</p>)}
      {trial && (
        <>
          <p><span className="state paged">✓</span> Replayed: pages after {trial.minutes} min, {count(trial.false_pages, "false page", "false pages")}, {count(trial.nights, "night", "nights")} with a page
            {trial.also.length > 0 && `, and it also catches ${trial.also.join(", ")}`}.</p>
          <pre className="code">{idea.terraform}</pre>
          <button className="main" onClick={onUse} disabled={busy}>Add to the file and replay</button>
        </>
      )}
    </div>
  );
}
