import { useEffect, useState } from "react";
import { getWays } from "./api";
import { Num } from "./Num";
import type { Decision, Portfolio, Role, Way, Work } from "./types";
import { PURPOSES, WEEKS, money, replaceWork, reply, signed } from "./view";

const EFFORT: [Role, string][] = [["data_engineer", "Data engineer"], ["ai_engineer", "AI engineer"],
  ["analyst", "Clinical analyst"], ["privacy", "Privacy reviewer"]];

export function Detail({ decision: d, work, portfolio, busy, onChange }: {
  decision: Decision; work: Work; portfolio: Portfolio; busy: boolean; onChange: (p: Portfolio) => Promise<boolean>;
}) {
  const [ways, setWays] = useState<Way[] | null>(null);
  const [failed, setFailed] = useState("");
  const blocked = d.status === "stop" || d.status === "late";
  const canRedesign = blocked || d.findings.length > 0;

  useEffect(() => {
    let live = true;
    setWays(null);
    setFailed("");
    if (canRedesign) getWays(portfolio, work.id).then((w) => live && setWays(w)).catch((e) => live && setFailed(e.message));
    return () => { live = false; };
  }, [portfolio, work.id, canRedesign]);

  const edit = (part: Partial<Work>) => onChange(replaceWork(portfolio, { ...work, ...part }));
  const answered = portfolio.replies.filter((r) => r.work === work.id);
  const name = (id: string) => portfolio.agreements.find((a) => a.id === id)?.name ?? id;

  return (
    <div className="panel">
      <span className={`chip ${d.status}`}>{d.label}</span>
      <h2>{d.name}</h2>
      <p>{d.reason}</p>
      <p className="small">Worth {money(d.worth_k)}{work.penalty_k > 0 && `: ${money(work.value_k)} of value and ${money(work.penalty_k)} of contract penalty avoided`}.
        Purpose: {PURPOSES[work.purpose]}.</p>
      {work.changes.length > 0 && <p className="small">Changed design: {work.changes.join("; ")}.</p>}

      {(d.status === "hold" || work.pinned) && <p>
        <button className="main" disabled={busy} onClick={() => edit({ pinned: !work.pinned })}>
          {work.pinned ? "Stop forcing it in" : "Force it in"}</button>
        {!work.pinned && d.swap && <span className="small"> {d.swap.cost_k ? `costs ${money(d.swap.cost_k)}` : "costs nothing"}</span>}</p>}

      {d.findings.length > 0 && <h3>What the agreements say</h3>}
      {d.findings.map((f) => <div className={`finding ${f.level}`} key={f.agreement + f.rule}>
        <b>{f.text}.</b>
        {f.quote && <blockquote>{f.quote}</blockquote>}
        <div className="small">{f.agreement_name}, reached through {f.path.join(", built from ")}</div>
        {f.level === "wait" && <>
          <div className="small">The answer takes up to {f.weeks} weeks.</div>
          <div className="row">
            <button disabled={busy} onClick={() => onChange(reply(portfolio, work.id, f, "granted"))}>Request granted</button>
            <button disabled={busy} onClick={() => onChange(reply(portfolio, work.id, f, "refused"))}>Request refused</button>
          </div></>}
      </div>)}
      {answered.map((r) => <p className="small" key={r.agreement + r.rule}>{name(r.agreement)}: request {r.answer}.{" "}
        <button className="link" disabled={busy} onClick={() => onChange({ ...portfolio, replies: portfolio.replies.filter((x) => x !== r) })}>
          Take the answer back</button></p>)}

      {canRedesign && <>
        <h3>{blocked ? "Ways out" : "Ways to skip the wait"}</h3>
        {failed && <p className="over">{failed}</p>}
        {!ways && !failed && <p className="small">Trying each change to the design</p>}
        {ways?.length === 0 && <p>{blocked
          ? "No change to the design clears this. It needs a new agreement, or it comes off the list."
          : "No change to the design avoids the request."}</p>}
        {ways?.map((w) => <div className="way" key={w.changes.join()}>
          <ul>{w.labels.map((l) => <li key={l}>{l}</li>)}</ul>
          <div className="small">
            {w.status === "start" ? `Live in week ${w.live_week}` : w.status === "hold" ? "Allowed, but no room for it this quarter" : "Allowed, but still misses its date"}.
            {" "}Plan becomes {money(w.total_k)} ({signed(w.gain_k)}).
            {w.out.length > 0 && ` Leaves out ${w.out.join(" and ")}.`}
            {w.asks.length > 0 && ` Still to ask: ${w.asks.join("; ")}.`}
          </div>
          <button className="main" disabled={busy} onClick={() => onChange(replaceWork(portfolio, w.work))}>Use this design</button>
        </div>)}
      </>}

      <details>
        <summary>Change the design or the numbers</summary>
        <div className="form">
          <label>How it works
            <select value={work.method} onChange={(e) => edit({ method: e.target.value as Work["method"] })}>
              <option value="train">Trains a model on the data</option>
              <option value="prompt">Asks a ready-made model</option>
              <option value="rules">Published rules, no model</option>
            </select></label>
          <label>Where it runs
            <select value={work.host} onChange={(e) => edit({ host: e.target.value as Work["host"] })}>
              <option value="own">Our own cloud</option>
              <option value="vendor_us">Vendor in the United States</option>
              <option value="vendor_abroad">Vendor abroad</option>
            </select></label>
          <label>Purpose
            <select value={work.purpose} onChange={(e) => edit({ purpose: e.target.value })}>
              {Object.entries(PURPOSES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select></label>
          <label><input type="checkbox" checked={work.human_review} onChange={(e) => edit({ human_review: e.target.checked })} /> A
            person confirms each result</label>
          <label>Smallest count shown (0 if none)
            <Num label="Smallest count shown" value={work.smallest_cell ?? 0} max={1000} onChange={(n) => edit({ smallest_cell: n || null })} /></label>
          <label>Value, $k <Num label="Value in thousands" value={work.value_k} max={100000} width={90} onChange={(n) => edit({ value_k: n })} /></label>
          <label>Penalty if late, $k <Num label="Penalty in thousands" value={work.penalty_k} max={100000} width={90} onChange={(n) => edit({ penalty_k: n })} /></label>
          <label>Due in week <Num label="Due in week" value={work.due_week} min={1} max={WEEKS} onChange={(n) => edit({ due_week: n })} /></label>
          {EFFORT.map(([r, label]) => <label key={r}>{label} weeks left
            <Num label={`${label} weeks left`} value={work.effort[r] ?? 0} max={60} step={0.5}
              onChange={(n) => edit({ effort: { ...work.effort, [r]: n } })} /></label>)}
          <fieldset><legend>Tables it needs</legend>
            {portfolio.tables.map((t) => {
              const on = work.uses.some((u) => u.table === t.id);
              return <label key={t.id}><input type="checkbox" checked={on} disabled={on && work.uses.length === 1}
                onChange={() => edit({ uses: on ? work.uses.filter((u) => u.table !== t.id) : [...work.uses, { table: t.id, share_lost: null }] })} />
                {" "}{t.name}{t.build_weeks > 0 && <span className="small"> ({t.build_weeks} weeks to build)</span>}</label>;
            })}</fieldset>
        </div>
      </details>
    </div>
  );
}
