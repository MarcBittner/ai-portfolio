import { useState } from "react";
import type { Edit } from "./App";
import { NumberField } from "./App";
import { change, isAgent, mergeFix, mergeWaiting, planFix, recordCheck, ruleOf, setMust } from "./edit";
import Evidence from "./Evidence";
import { count, day, money, shortDay, STATE } from "./format";
import Record from "./Record";
import type { Capability as Cap, CapabilityView, Check, Cell, Commit, CriterionView, Workspace } from "./types";

interface Props { w: Workspace; c: Cap; view: CapabilityView; edit: Edit }

export default function Capability({ w, c, view, edit }: Props) {
  const here = (what: string, f: (c: Cap) => Cap) => void edit(what, (x) => change(x, c.id, f));
  const head = c.commits[c.commits.length - 1];
  return <section id="detail" className="detail">
    <h2>{c.name}</h2>
    <p className="lead">{c.about} <span className="soft">Demand: {c.demand.source}.</span></p>
    <div className="two">
      <div>
        <h3>What each tick is worth on build {head.id}</h3>
        <Lost view={view} />
        <Proof c={c} view={view} here={here} />
      </div>
      <div>
        <Plan w={w} c={c} view={view} here={here} />
        <WaitingList c={c} view={view} here={here} />
      </div>
    </div>
    <Evidence w={w} c={c} edit={edit} />
    <Record w={w} c={c} />
  </section>;
}

function Lost({ view }: { view: CapabilityView }) {
  const n = view.lostToAgents + view.lostToPeople;
  if (n === 0) return <p>No tick was lost to a later change.</p>;
  return <p>{count(n, "tick")} lost to later changes: {view.lostToAgents} to agents, {view.lostToPeople} to people.</p>;
}

/** Cells that say the same are told once. */
function told(cells: Cell[]) {
  const groups: { cell: Cell; on: string[] }[] = [];
  for (const cell of cells) {
    const same = groups.find((g) => g.cell.reason === cell.reason && g.cell.state === cell.state);
    if (same) same.on.push(cell.platform); else groups.push({ cell, on: [cell.platform] });
  }
  return groups;
}

function Proof({ c, view, here }: { c: Cap; view: CapabilityView; here: (what: string, f: (c: Cap) => Cap) => void }) {
  return <>
    <p className="legend"><span><i className="dot run" /> run that counts most</span><span><i className="dot cut" /> change that ended it</span><span><i className="line" /> proof still good</span><span><i className="line gone" /> proof gone</span></p>
    <div className="scroll"><table className="proof">
      <thead><tr><th>Core's criterion</th><th>Builds, oldest to newest</th><th>Today</th></tr></thead>
      <tbody>{c.criteria.map((k) => {
        const v = view.criteria.find((x) => x.id === k.id)!;
        const groups = told(v.cells);
        return <tr key={k.id}>
          <td><b>{k.id}</b> {k.text}{k.sessions > 0 && <span className="soft"> ({k.sessions.toLocaleString("en-US")} sessions)</span>}
            <select aria-label={`Rule for ${k.id}`} value={ruleOf(k)} onChange={(e) => { const rule = e.target.value; here(`Rule for ${k.id}`, (x) => setMust(x, k.id, rule)); }}>
              <option value="must">must be proved</option>
              <option value="cheaper">prove it or carry it, the cheaper</option>
              <option value="carry">carry as a risk, {k.supportHours} h of help</option>
            </select></td>
          <td><Strip c={c} v={v} /></td>
          <td>{groups.map((g) => <div key={g.cell.platform} className="cell"><span className={"chip " + STATE[g.cell.state][1]}>{STATE[g.cell.state][0]}</span>
            {v.cells.length > 1 && <small className="soft"> {g.on.join(", ")}</small>}<p>{g.cell.reason}</p></div>)}</td>
        </tr>;
      })}</tbody>
    </table></div>
  </>;
}

function Strip({ c, v }: { c: Cap; v: CriterionView }) {
  const worst = v.cells.find((x) => x.state === v.state)!;
  const run = c.runs.find((r) => r.id === worst.runId);
  // Long histories are cut to the builds that matter: from the run on, at most 14.
  const from = Math.max(0, Math.min(run ? c.commits.findIndex((m) => m.id === run.commit) - 1 : c.commits.length, c.commits.length - 6));
  const list = c.commits.slice(from, from + 14);
  const at = (id?: string | null) => list.findIndex((m) => m.id === id);
  const x = (i: number) => 12 + i * (list.length > 8 ? 16 : 24);
  const start = at(run?.commit), end = at(worst.brokenBy);
  const words = run ? `Run on build ${run.commit}${worst.brokenBy ? `, ended by ${worst.brokenBy}` : ""}` : "No run";
  return <svg width={x(list.length - 1) + 12} height="34" role="img" aria-label={words}>
    <line x1={x(0)} x2={x(list.length - 1)} y1="17" y2="17" className="base" />
    {start >= 0 && run!.pass && <line x1={x(start)} x2={x(end >= 0 ? end : list.length - 1)} y1="17" y2="17" className="alive" />}
    {end >= 0 && <line x1={x(end)} x2={x(list.length - 1)} y1="17" y2="17" className="gone" />}
    {list.map((m, i) => <g key={m.id}><title>{`${m.id}, ${shortDay(m.on)}, ${m.by}: ${m.summary}`}</title>
      {i === end ? <path d={`M${x(i) - 5} 12l10 10m0-10l-10 10`} className="cutmark" />
        : i === start ? <circle cx={x(i)} cy="17" r="6" className={run!.pass ? "pass" : "fail"} />
        : <circle cx={x(i)} cy="17" r="2.5" className="build" />}</g>)}
  </svg>;
}

function Plan({ w, c, view, here }: Props2) {
  const p = view.plan;
  if (!p) return <div className="box"><h3>No way to ready yet</h3>{view.blocked.map((b) => <p key={b}>{b}</p>)}{view.criteria.filter((k) => (k.state === "failed" || k.state === "unstable") && view.blocked.some((b) => b.startsWith(k.id + ":"))).map((k) => <NewFix key={k.id} c={c} id={k.id} here={here} />)}</div>;
  const lab = (id: string | null) => w.labs.find((l) => l.id === id)?.name;
  const now = c.checks.filter((q) => p.startNow.includes(q.id));
  // A run made before the fix lands would only record the old behaviour, unless the fix leaves its files alone.
  const later = c.checks.filter((q) => p.checks.includes(q.id) && !p.startNow.includes(q.id));
  const proved = (ids: string[]) => ids.length > 0 && ids.every((id) => view.criteria.find((k) => k.id === id)?.state === "holds");
  const step = (q: Check, waits: boolean) => <li key={q.id}><b>{q.kind === "review" ? "Read" : "Run"}</b> {q.name} <small className="soft">{q.hours} h{q.lab ? `, ${count(q.labDays, "day")} in ${lab(q.lab)}` : ""}, for {q.criteria.join(", ")}{waits && proved(q.criteria) ? ", because the fix changes its files" : ""}</small>
    <button disabled={waits} onClick={() => here(`${q.name}: passed`, (x) => recordCheck(x, q.id, true, w.today))}>{q.kind === "review" ? "Test is sound" : "Passed"}</button>
    <button disabled={waits} onClick={() => here(`${q.name}: failed`, (x) => recordCheck(x, q.id, false, w.today))}>{q.kind === "review" ? "Test is not sound" : "Failed"}</button></li>;
  const nothing = p.fixes.length + p.checks.length === 0;
  return <div className="box">
    <h3>Cheapest way to ready</h3>
    {nothing ? <p>Nothing left to run. The build can be handed over as it is.</p> : <p>{count(p.hours, "hour")}, {money(p.hours * w.hourlyCost)}. {view.lever ?? ""}</p>}
    {now.length > 0 && <p><b>Start these now.</b> The fix leaves their files alone. Until the handoff, no other merge may touch those files.</p>}
    {now.length > 0 && <ol className="steps">{now.map((q) => step(q, false))}</ol>}
    {now.length > 0 && <p><b>Then, in this order:</b></p>}
    <ol className="steps">
      {c.fixes.filter((f) => p.fixes.includes(f.id)).map((f) => <li key={f.id}><b>Fix</b> {f.name} <small className="soft">{f.hours} h, for {f.criteria.join(", ")}</small>
        <button onClick={() => here(`Fixed: ${f.name}`, (x) => mergeFix(x, f.id, w.today))}>Mark fixed</button></li>)}
      {!nothing && <li><b>Freeze the build</b> {view.lastMerge ? <>after {day(view.lastMerge)}, the last safe day for {p.fixes.length ? "the fix" : "a merge"}</> : view.daysShort > 0 ? "at once: the checks alone need the time" : "today"}</li>}
      {later.map((q) => step(q, p.fixes.length > 0))}
      {p.carried.map((id) => <li key={id}><b>Carry as a named risk</b> {id} {c.criteria.find((k) => k.id === id)!.text} <small className="soft">{c.criteria.find((k) => k.id === id)!.supportHours} h of help after the handoff</small></li>)}
    </ol>
    {!nothing && <p className="soft">{later.length > 0 && p.fixes.length > 0 && "The runs after the fix can be recorded once it is marked fixed. "}This assumes that each check passes. {view.ready && `Ready on ${day(view.ready)}. `}{view.daysShort > 0 && `Waiting for ${day(w.nextOpening)} costs about ${money(view.waitCost)}.`}</p>}
  </div>;
}

type Props2 = { w: Workspace; c: Cap; view: CapabilityView; here: (what: string, f: (c: Cap) => Cap) => void };

function NewFix({ c, id, here }: { c: Cap; id: string; here: Props2["here"] }) {
  const watch = c.criteria.find((k) => k.id === id)!.watches[0].replace(/^[^:/]+:\s*/, "");
  const [hours, setHours] = useState(16);
  const [files, setFiles] = useState(watch);
  return <div className="form"><b>Plan a fix for {id}</b>
    <NumberField label="Hours" value={hours} min={0} max={10000} set={setHours} />
    <label>Files it will touch, one a line<textarea rows={2} value={files} onChange={(e) => setFiles(e.target.value)} /></label>
    <button className="main" onClick={() => here(`Planned a fix for ${id}`, (x) => planFix(x, id, hours, files.split("\n").map((s) => s.trim()).filter(Boolean)))}>Add the fix</button></div>;
}

function WaitingList({ c, view, here }: Omit<Props2, "w">) {
  if (view.waiting.length === 0) return <div className="box"><h3>Changes waiting to merge</h3><p>None.</p></div>;
  const tone = (v: string) => (v === "Hold" ? "bad" : v === "Merge now" ? "good" : "warn");
  const by = (m: Commit) => (isAgent(m.by) ? `${m.by}, a coding agent` : m.by);
  return <div className="box"><h3>Changes waiting to merge</h3><p className="soft">Each one judged alone, against this plan.</p>
    <ul className="waiting">{view.waiting.map((v) => {
      const m = c.waiting.find((x) => x.id === v.commit)!;
      return <li key={m.id}><span className={"chip " + tone(v.verdict)}>{v.verdict}</span> <b>{m.summary}</b> <small className="soft">{m.id}, {by(m)}</small><p>{v.reason}</p>
        <button onClick={() => here(`Merged ${m.id}. ${v.reason}`, (x) => mergeWaiting(x, m.id))}>Merge it and see</button></li>;
    })}</ul></div>;
}
