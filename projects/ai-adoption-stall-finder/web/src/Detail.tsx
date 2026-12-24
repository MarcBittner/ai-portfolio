import { useState } from "react";
import { type Ask, call, type Group } from "./api";
import { cell, percent, plural, STATE } from "./view";

type Verdict = { verdict: string; reason: string };
type Draft = { text: string; by: "model" | "rules"; source: string; check: string };
const VERDICT: Record<string, string> = {
  right: "Yes, start here", too_early: "Too early", not_the_break: "Do not book it", unknown: "Not proven",
};

export function Detail({ group: g, ask, actions, assume }: {
  group: Group; ask: Ask; actions: Record<string, string>; assume: (link: string, on: boolean) => void;
}) {
  const [action, setAction] = useState("workshop");
  const [verdict, setVerdict] = useState<Verdict | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const first = g.steps[0];

  const go = async (what: string, work: () => Promise<void>) => {
    setBusy(what);
    setError("");
    try { await work(); } catch (e) { setError((e as Error).message); } finally { setBusy(""); }
  };

  return (
    <section aria-label={g.name}>
      <h2>{g.name} <span className={`state ${g.state}`}>{STATE[g.state]}</span></h2>
      <p>{g.habit} of {g.people} people ({percent(g.habit, g.people)}%) use it weekly.
        {g.room.people > 0 && g.steps.length > 0 && <> {g.state === "slipping" ? "Winning back" : "Reaching the goal means"}{" "}
          {plural(g.room.people, "more person", "more people")}
          {g.room.hours > 0 && <>, worth about <b>{g.room.hours} hours a week</b> if each
            saves {g.room.each} hours, like the average weekly user in {g.room.like}</>}.</>}
      </p>
      <ol className="chain">
        {g.links.map((l) => {
          const c = cell(l, g);
          return (
            <li key={l.key} className={c.kind}>
              <span className={`cell ${c.kind}`}>{c.text}</span>
              <div>
                <b>{l.label}</b>
                <p>{l.evidence}</p>
                {l.key === g.first_break && first && (
                  <div className="move">
                    {g.steps.filter((s) => s.link === l.key).map((s) => (
                      <p key={s.action}><b>{s.title}.</b> {s.detail} <span className="nowrap">{plural(s.hours, "hour")} of
                        yours,</span> {plural(s.days, "travel day")}, {plural(s.weeks, "week")}.</p>
                    ))}
                    <button className="main" onClick={() => assume(l.key, true)}>Assume this is fixed</button>
                  </div>
                )}
                {l.status === "assumed" && (
                  <button onClick={() => assume(l.key, false)}>Undo</button>
                )}
              </div>
            </li>
          );
        })}
      </ol>
      {!g.first_break && first && <p className="move"><b>{first.title}.</b> {first.detail}</p>}
      {!first && g.assumed && ["stalled", "slipping"].includes(g.state) && (
        <p className="move">With what you assumed, all links that can be judged hold. Look at weekly use again four weeks
          after the last fix.</p>
      )}
      {g.workshop && <p><span className={`tag ${g.workshop.verdict}`}>{g.workshop.verdict === "hold" ? "Hold" : "Keep"}</span>{" "}
        the booked workshop ({plural(g.workshop.hours, "hour")}, {plural(g.workshop.days, "travel day")}). {g.workshop.why}</p>}

      <h3>Check an idea before you book it</h3>
      <div className="row">
        <select aria-label="Idea" disabled={busy !== ""} value={action} onChange={(e) => { setAction(e.target.value); setVerdict(null); }}>
          {Object.entries(actions).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <button disabled={busy !== ""} onClick={() => go("idea", async () =>
          setVerdict(await call<Verdict>("/api/idea", { ...ask, group: g.id, action })))}>Check idea</button>
      </div>
      {verdict && <p className={`verdict ${verdict.verdict}`} role="status"><b>{VERDICT[verdict.verdict]}.</b> {verdict.reason}</p>}

      {first && (
        <>
          <h3>Ask the site leader</h3>
          <button disabled={busy !== ""} onClick={() => go("note", async () =>
            setDraft(await call<Draft>("/api/note", { ...ask, group: g.id })))}>
            {busy === "note" ? "Writing…" : "Draft note"}</button>
          {draft && (
            <div className="note" role="status">
              <p className={`by ${draft.by}`}><b>{draft.source}.</b> {draft.check}</p>
              <p className="body">{draft.text}</p>
              <p className="muted">Nothing is sent. Copy it into your own mail.</p>
            </div>
          )}
        </>
      )}
      {error && <p className="alert" role="alert">{error}</p>}
    </section>
  );
}
