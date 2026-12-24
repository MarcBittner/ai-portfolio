import { useRef, useState } from "react";
import { SKILLS, readBoard } from "./board";
import { dateOf, planStart } from "./calendar";
import { isReady } from "./evidence";
import { DateBox, Field, Num, once } from "./fields";
import type { Board, Capability, Partner, Person } from "./types";
import { SKILL_NAMES, readiness } from "./view";

export function TeamTab({ board, commit }: { board: Board; commit: (b: Board, title: string) => void }) {
  const [errors, setErrors] = useState<string[]>([]);
  const [text, setText] = useState("");
  const file = useRef<HTMLInputElement>(null);
  const person = (id: string, part: Partial<Person>, what: string) => commit({ ...board, people: board.people.map((p) => (p.id === id ? { ...p, ...part } : p)) }, what);
  const partner = (id: string, part: Partial<Partner>, what: string) => commit({ ...board, partners: board.partners.map((p) => (p.id === id ? { ...p, ...part } : p)) }, what);
  const part = (c: Capability, change: Partial<Capability>) => commit({ ...board, capabilities: board.capabilities.map((x) => (x.id === c.id ? { ...x, ...change } : x)) }, `${c.name} changed`);

  const load = (source: string) => {
    const r = readBoard(source);
    if ("errors" in r) return setErrors(r.errors);
    setErrors([]);
    setText("");
    commit(r.board, "Your board was loaded");
  };
  const download = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(board, null, 2)], { type: "application/json" }));
    a.download = "launch-board.json";
    a.click();
    URL.revokeObjectURL(a.href);
  };
  const addPerson = () => {
    const n = board.people.length + 1;
    commit({ ...board, people: [...board.people, { id: `p${Date.now()}`, name: `Engineer ${n}`, skills: ["integration"], daysPerWeek: 5, away: [] }] }, `Engineer ${n} added`);
  };

  return (
    <>
      <section className="head"><div><h1>The team, and what is really ready</h1><p>Every number here feeds the dates. Change one and the promises are worked out again.</p></div></section>
      <section className="panel"><div className="row between"><h2>People</h2><button disabled={board.people.length >= 12} onClick={addPerson}>Add a person</button></div>
        <div className="scroll"><table className="cards"><thead><tr><th>Name</th><th>Can do</th><th>Days a week</th><th>Away from</th><th>Away until</th><th /></tr></thead><tbody>
          {board.people.map((p) => {
            const away = p.away[0];
            const first = planStart(board.asOf);
            return (
              <tr key={p.id}><td><input aria-label={`Name of ${p.name}`} defaultValue={p.name} maxLength={80} onBlur={(e) => { const name = e.target.value.trim(); if (name && name !== p.name) person(p.id, { name }, `${name} renamed`); else e.target.value = p.name; }} /></td>
                <td data-label="Can do"><div>{SKILLS.map((s) => <label className="check" key={s}><input type="checkbox" checked={p.skills.includes(s)} aria-label={`${p.name}: ${SKILL_NAMES[s]}`}
                  onChange={() => person(p.id, { skills: p.skills.includes(s) ? p.skills.filter((x) => x !== s) : [...p.skills, s] }, `Skills of ${p.name} changed`)} /> {SKILL_NAMES[s]}</label>)}</div></td>
                <td data-label="Days a week"><Num label={`Days a week of ${p.name}`} value={p.daysPerWeek} max={5} onChange={(daysPerWeek) => person(p.id, { daysPerWeek }, `${p.name} works ${daysPerWeek} days a week`)} /></td>
                <td data-label="Away from"><DateBox optional label={`${p.name} away from`} value={away?.from ?? null} onChange={(from) => person(p.id, { away: from ? [{ from, to: away && away.to >= from ? away.to : from }, ...p.away.slice(1)] : p.away.slice(1) }, `Leave of ${p.name} changed`)} /></td>
                <td data-label="Away until"><DateBox optional label={`${p.name} away until`} value={away?.to ?? null} onChange={(to) => person(p.id, { away: to ? [{ from: away && away.from <= to ? away.from : to < first ? to : away ? to : dateOf(first, 0), to }, ...p.away.slice(1)] : p.away.slice(1) }, `Leave of ${p.name} changed`)} /></td>
                <td><button className="link" onClick={once(() => commit({ ...board, people: board.people.filter((x) => x.id !== p.id) }, `${p.name} removed`))}>Remove</button></td></tr>
            );
          })}</tbody></table></div></section>
      <section className="panel"><h2>Partners you could book</h2><div className="scroll"><table className="cards"><thead><tr><th>Partner</th><th>Can do</th><th>$ per day</th><th>Weeks</th><th>Can start in, working days</th></tr></thead><tbody>
        {board.partners.map((p) => <tr key={p.id}><td><strong>{p.name}</strong></td>
          <td data-label="Can do"><select aria-label={`Skill of ${p.name}`} value={p.skill} onChange={(e) => partner(p.id, { skill: e.target.value as Partner["skill"] }, `${p.name} changed`)}>{SKILLS.map((s) => <option key={s} value={s}>{SKILL_NAMES[s]}</option>)}</select></td>
          <td data-label="$ per day"><Num label={`Rate of ${p.name}`} value={p.ratePerDay} max={100000} onChange={(ratePerDay) => partner(p.id, { ratePerDay }, `${p.name} changed`)} /></td>
          <td data-label="Weeks"><Num label={`Weeks of ${p.name}`} value={p.weeks} min={1} max={52} onChange={(weeks) => partner(p.id, { weeks }, `${p.name} changed`)} /></td>
          <td data-label="Can start in, working days"><Num label={`Start of ${p.name}`} value={p.startsInDays} max={200} onChange={(startsInDays) => partner(p.id, { startsInDays }, `${p.name} changed`)} /></td></tr>)}</tbody></table></div></section>
      <section className="panel"><h2>What is ready</h2><p className="quiet">A few good test calls can be luck. A language counts as ready only when we can be 95% sure that its true pass rate reaches the bar.</p>
        <div className="scroll"><table className="cards"><thead><tr><th>Part</th><th>State</th><th>Test calls passed</th><th>Out of</th><th>Bar, %</th><th>Days if the region does it</th></tr></thead><tbody>
          {board.capabilities.map((c) => {
            const e = c.evidence;
            return (
              <tr key={c.id}><td><strong>{c.name}</strong></td>
                <td data-label="State"><span className={`answer ${isReady(c) ? "safe" : "late"}`}><i>{isReady(c) ? "✓" : "✕"}</i>{readiness(c)}</span></td>
                {e ? <><td data-label="Test calls passed"><Num label={`${c.name}: passed`} value={e.passed} max={e.total} onChange={(passed) => part(c, { evidence: { ...e, passed } })} /></td>
                  <td data-label="Out of"><Num label={`${c.name}: test calls`} value={e.total} max={1e6} onChange={(total) => part(c, { evidence: { ...e, total, passed: Math.min(e.passed, total) } })} /></td>
                  <td data-label="Bar, %"><Num label={`${c.name}: bar`} value={e.bar} min={50} max={99} onChange={(bar) => part(c, { evidence: { ...e, bar } })} /></td></>
                  : <td colSpan={3} data-label="Set by hand"><label className="check"><input type="checkbox" checked={c.ready} aria-label={`${c.name} is ready`} onChange={() => part(c, { ready: !c.ready })} /> ready</label></td>}
                <td data-label="Days if the region does it">{c.ownDays === null ? <button onClick={() => part(c, { ownDays: 20 })}>Only Product can. Plan 20 days for the region</button>
                  : <Num label={`${c.name}: days`} value={c.ownDays} max={200} onChange={(ownDays) => part(c, { ownDays })} />}</td></tr>
            );
          })}</tbody></table></div></section>
      <section className="panel two"><div><h2>Where data must stay in the country</h2><p className="quiet">Sample rules. Have a local lawyer confirm them.</p>
        <ul className="plain">{board.markets.map((m) => <li key={m.id}><label className="check"><input type="checkbox" checked={m.inCountry}
          onChange={() => commit({ ...board, markets: board.markets.map((x) => (x.id === m.id ? { ...x, inCountry: !x.inCountry } : x)) }, `Data rule for ${m.name} changed`)} /> {m.name}</label></li>)}</ul></div>
        <div><h2>Days each step takes</h2><div className="fields">{([["scoping", "Scoping"], ["security", "Security review"], ["connect", "Connect one system"], ["acceptance", "Acceptance calls"], ["pilot", "Pilot on live traffic"]] as const).map(([k, name]) => (
          <Field key={k} label={name}><Num label={name} value={board.effort[k]} max={60} onChange={(n) => commit({ ...board, effort: { ...board.effort, [k]: n } }, `${name} now takes ${n} days`)} /></Field>))}</div></div></section>
      <section className="panel"><h2>Use your own board</h2><p className="quiet">The board lives in this browser. Save it to a file, edit it, and load it again. Loading replaces the board on screen; Undo brings it back.</p>
        <div className="row"><button onClick={download}>Save the board to a file</button><button onClick={() => file.current?.click()}>Load a board file</button>
          <input ref={file} type="file" accept=".json,application/json" hidden onChange={async (e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) (f.size > 500_000 ? setErrors(["The file is larger than 500 KB."]) : load(await f.text())); }} /></div>
        <label className="field"><span>Or paste a board</span><textarea rows={4} value={text} onChange={(e) => setText(e.target.value)} placeholder='{"version": 1, ...}' /></label>
        <button disabled={!text.trim()} onClick={() => load(text)}>Load the pasted board</button>
        {errors.length > 0 && <div className="error" role="alert"><strong>The board was not loaded.</strong><ul>{errors.map((x) => <li key={x}>{x}</li>)}</ul></div>}</section>
    </>
  );
}
