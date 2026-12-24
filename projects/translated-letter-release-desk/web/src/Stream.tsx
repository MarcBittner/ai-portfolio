import { useState } from "react";
import { planLanguage } from "./plan";
import { changeVersion, decisionsOf, finishReread, logReads, recordFix, reportError, setTemplate, type State } from "./store";
import { Chip, count, hours, num, NumberField, Range, STAKES, today } from "./parts";

export function StreamPage({ state, id, act }: { state: State; id: string; act: (s: State, said: string) => void }) {
  const d = decisionsOf(state).find((x) => x.stream.id === id)!;
  const s = d.stream;
  const e = d.evidence;
  const incident = state.incidents.find((i) => i.stream === id);
  const [what, setWhat] = useState("");
  const [found, setFound] = useState(0);
  const [version, setVersion] = useState("");
  const [fault, setFault] = useState("");
  const [letters, setLetters] = useState(0);
  const [serious, setSerious] = useState(0);
  const [qualified, setQualified] = useState(true);
  const template = state.templates[id];
  const plan = planLanguage(s.language, state);
  const limit = s.stakes === "rights" ? state.settings.stop : state.settings.limits[s.stakes];
  const reads = state.reads.map((r, i) => ({ ...r, i })).filter((r) => r.stream === id).reverse();
  const name = `${s.letter}, ${s.language}`;
  const reach = plan.jobs.find((j) => j.stream.id === id && j.kind === "read");
  const weeks = d.missing && reach?.done ? Math.ceil(d.missing / reach.done) : null;
  const canLog = letters >= 1 && serious <= letters;
  const reread = incident && incident.found === null;

  function use(next: State | string, said: string) {
    if (typeof next === "string") return setFault(next);
    setFault("");
    setVersion("");
    act(next, said);
  }

  return (
    <>
      <p className="crumb"><a href="#/letters">← All letters</a></p>
      <h1>{name}</h1>
      <p className="lead">{s.partner}. {count(s.volume, "letter")} a week, {STAKES[s.stakes]}. Model or prompt in use: <b>{s.version}</b>.</p>

      {incident && (
        <section className="incident" aria-label="Open error">
          <h2>Error open: {incident.what}</h2>
          <ol className="steps">
            <li className="done"><b>AI drafts are off.</b> A translator writes the {num(s.volume)} letters of this week by hand, {num(s.handMin)} minutes each.</li>
            <li className={reread ? "now" : "done"}>
              {reread ? <>
                <b>Read the {num(incident.toReread)} letters that went out unread on {incident.version}.</b> That takes {hours((incident.toReread * s.readMin) / 60)} and goes before all other {s.language} work.
                <div className="actions">
                  <NumberField label="Letters that were wrong" value={found} low={0} high={incident.toReread} onChange={setFound} />
                  <button onClick={() => use(finishReread(state, id, found, today()), `${count(incident.toReread, "sent letter")} read again, ${num(found)} wrong.${found ? " Send those residents a corrected letter." : ""}`)}>All re-read</button>
                </div>
              </> : <><b>{incident.toReread ? `${num(incident.toReread)} sent letters read again, ${num(incident.found!)} wrong.` : "No other letter went out unread."}</b>{incident.found! > 0 && ` Send ${count(incident.found!, "resident")} a corrected letter.`}</>}
            </li>
            <li className={reread ? "" : "now"}>
              <b>Correct the prompt or change the model.</b> The new version starts with an empty log.
              {!reread && <div className="actions">
                <div className="field"><label htmlFor="fix">Name of the corrected version</label>
                  <input id="fix" className="long" maxLength={60} value={version} placeholder="January prompt" onChange={(x) => setVersion(x.target.value)} /></div>
                <button onClick={() => use(recordFix(state, id, version), `${name} runs on ${version.trim()}. A person reads each letter until the log is long enough again.`)}>Record the fix</button>
              </div>}
              {fault && <p className="error" role="alert">{fault}</p>}
            </li>
          </ol>
        </section>
      )}

      <div className="two">
        <section>
          <h2><Chip verdict={d.verdict} /></h2>
          <p>{d.reason}</p>
          <Range evidence={e} limit={limit} limitName={s.stakes === "rights" ? "Stop line" : "Your limit"} />
          {d.verdict === "read" && d.missing !== null && <p className="sum"><b>{num(d.missing)} more letters without a serious error</b> and a spot check is enough.
            {weeks ? ` This week's hours reach ${num(reach!.done)} of them, so that takes about ${count(weeks, "week")}.` : " This week's hours do not reach any of them."}</p>}
          {d.verdict === "spot" && <p className="sum">Read <b>{num(d.sample)}</b> of the {num(s.volume)} letters each week, picked at random. If 1 in 10 suddenly went wrong, that sample would show it with 95% certainty.</p>}
          {s.stakes === "rights" && d.verdict === "read" && <p className="sum">The log cannot lift this rule. A fixed text can: the part a translator wrote once needs no AI and no new reading.</p>}
        </section>
        <section>
          <h2>What happened?</h2>
          {!incident && <form onSubmit={(x) => { x.preventDefault(); use(reportError(state, id, what.trim() || "not described", today()), `${name} is stopped. ${count(Math.max(0, s.unread - 1), "sent letter")} must be read again.`); }}>
            <h3>A resident got a letter with a serious error</h3>
            <div className="actions">
              <div className="field"><label htmlFor="what">What was wrong</label>
                <input id="what" className="long" maxLength={80} value={what} placeholder="“Bring” became “send”" onChange={(x) => setWhat(x.target.value)} /></div>
              <button className="danger">Report a serious error</button>
            </div>
          </form>}
          <form onSubmit={(x) => {
            x.preventDefault();
            if (!canLog) return;
            use(logReads(state, id, { letters, serious, qualified, note: "" }, today()), `${count(letters, "read")} logged for ${s.version}.`);
            setLetters(0); setSerious(0);
          }}>
            <h3>Someone read more drafts of {s.version}</h3>
            <div className="actions">
              <NumberField label="Letters read" value={letters} low={0} high={100_000} onChange={setLetters} />
              <NumberField label="Serious errors" value={serious} low={0} high={100_000} onChange={setSerious} />
              <button className="second" disabled={!canLog}>Add to the log</button>
            </div>
            <label className="check"><input type="checkbox" checked={qualified} onChange={(x) => setQualified(x.target.checked)} /> The reader passed a language test</label>
            {serious > letters && <small className="error">More errors than letters.</small>}
          </form>
          {!incident && <form onSubmit={(x) => { x.preventDefault(); use(changeVersion(state, id, version), `${name} runs on ${version.trim()}. Reads of ${s.version} no longer count.`); }}>
            <h3>The model or the prompt changed</h3>
            <div className="actions">
              <div className="field"><label htmlFor="version">Name of the new version</label>
                <input id="version" className="long" maxLength={60} value={version} onChange={(x) => setVersion(x.target.value)} /></div>
              <button className="second" disabled={!version.trim()}>Switch version</button>
            </div>
            {fault && <p className="error" role="alert">{fault}</p>}
          </form>}
        </section>
      </div>

      {s.fixed > 0 && (
        <section>
          <h2>Use a fixed text instead of AI</h2>
          <p>{s.fixed}% of these letters have no free text. A translator writes that text once ({hours(s.templateHours)}), and code fills in names, dates and amounts.</p>
          <div className="actions">
            {!template && <button className="second" onClick={() => use(setTemplate(state, id, "planned"), `${name}: a fixed text is planned.`)}>Plan the fixed text</button>}
            {template === "planned" && <button onClick={() => use(setTemplate(state, id, "ready"), `${name}: the fixed text is in use.`)}>The fixed text is ready</button>}
            {template && <button className="second" onClick={() => use(setTemplate(state, id, null), `${name}: back to AI drafts for all letters.`)}>Go back to drafts</button>}
            {template && <span className="note">{template === "planned" ? "Planned for this week." : "In use. Only the letters with free text are still drafted by AI."}</span>}
          </div>
        </section>
      )}

      <section>
        <h2>Reads</h2>
        <p className="note top">{num(e.counted)} count. {e.oldVersion > 0 && `${num(e.oldVersion)} are of an earlier version. `}{e.unqualified > 0 && `${num(e.unqualified)} are by a reader without a language test. `}</p>
        <div className="scroll">
          <table className="stack">
            <thead><tr><th>Date</th><th>Version</th><th>Reader</th><th className="n">Letters</th><th className="n">Serious errors</th><th>Counts?</th><th>What was wrong</th></tr></thead>
            <tbody>
              {reads.map((r) => (
                <tr key={r.i} className={r.version === s.version && r.qualified ? "" : "off"}>
                  <td className="nowrap">{r.date}</td><td data-label="Version">{r.version}</td><td data-label="Reader">{r.reviewer || "–"}</td><td className="n" data-label="Letters">{num(r.letters)}</td><td className="n" data-label="Serious errors">{num(r.serious)}</td>
                  <td data-label="Counts?">{r.version !== s.version ? "No, earlier version" : r.qualified ? "Yes" : r.serious ? "Only the errors, no language test" : "No, no language test"}</td><td data-label="What was wrong">{r.note || "–"}</td>
                </tr>
              ))}
              {!reads.length && <tr><td colSpan={7}>No reads yet.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
