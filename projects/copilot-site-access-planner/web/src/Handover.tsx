import type { SiteView } from "./App";
import { closed, people, type Context, type Control } from "./engine/plan";
import { record, TEST_NOTE, tests } from "./engine/record";
import { drift, rehearse, type Run } from "./engine/rehearse";
import { script } from "./engine/script";
import type { Tenant } from "./engine/tenant";
import { count, list } from "./words";

type Props = {
  tenant: Tenant; newer: Tenant | null; ctx: Context; views: SiteView[]; own: boolean;
  run: { run: Run; onNewer: boolean } | null; setRun: (r: { run: Run; onNewer: boolean } | null) => void; replan: () => void; toSites: () => void;
};

export function save(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain" })), a = document.createElement("a");
  a.href = url; a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Handover({ tenant, newer, ctx, views, own, run, setRun, replan, toSites }: Props) {
  const planned = views.filter((v) => v.chosen.actions.length);
  if (!planned.length) return (
    <section><h2>Nothing to rehearse yet</h2><p>Choose controls on at least one site first.</p><button className="main" onClick={toSites}>Go to the sites</button></section>
  );
  const plan = Object.fromEntries(planned.map((v) => [v.name, v.chosen.controls])) as Record<string, Control[]>;
  const go = (t: Tenant, onNewer: boolean) => setRun({ run: rehearse(tenant, t, plan, ctx), onNewer });
  const failed = run?.run.sites.filter((s) => s.result !== "passed") ?? [];
  const gaps = [
    ...views.filter((v) => !closed(v.chosen)).map((v) => `${v.name} stays open to wrong answers from Copilot.`),
    ...planned.filter((v) => v.chosen.cutOff.length).map((v) => `${v.name}: ${list(people(v.chosen.cutOff))} will be locked out.`),
  ];
  const changes = newer ? drift(tenant, newer) : [];
  const ready = !!run && !failed.length && (run.onNewer || !newer);
  const actions = planned.flatMap((v) => v.chosen.actions);
  const ps = ready ? script(tenant, actions) : "";
  const doc = () => record(tenant, planned.map((v) => ({ site: v.name, e: v.chosen, stopgapFor: v.stopgapFor })),
    Object.fromEntries(views.map((v) => [v.name, v.advice.today])), ctx, run?.run ?? null);

  return (
    <>
      <section>
        <h2>Rehearse the change</h2>
        <p>Runs the {count(actions.length, "step")} on a copy of the export, one at a time. After each step it checks that nobody is locked out whom the plan keeps. At the end of a site it checks that Copilot, and people opening files by hand, reach only what the plan said. A site that fails is put back.</p>
        {gaps.length > 0 && <div className="errors gap"><b>The plan itself has gaps. A rehearsal only shows that it does what it says:</b><ul>{gaps.map((g) => <li key={g}>{g}</li>)}</ul></div>}
        <div className="row">
          {newer ? <>
            <button className="main" onClick={() => go(newer, true)}>Rehearse on the newer export</button>
            <button onClick={() => go(tenant, false)}>Rehearse on the export you planned with</button>
          </> : <button className="main" onClick={() => go(tenant, true)}>Rehearse</button>}
        </div>
        <p className="muted">{newer ? `The plan was made on an older export. ${own ? "The newer one you loaded" : "One taken on the morning of the change"} has ${count(changes.length, "difference")}.`
          : own ? "Load a newer export on the page Your own export to see if the plan still holds." : "The plan is made on the newest export."}</p>
      </section>

      {run && (
        <section aria-live="polite">
          <h2 className={failed.length ? "badline" : "okline"}>{failed.length ? `Stopped on ${list(failed.map((s) => s.site))}` : `${count(run.run.sites.length, "site")} passed`}</h2>
          {failed.length > 0 && run.onNewer && newer && <>
            <p>What changed since the plan was made:</p>
            <ul>{changes.slice(0, 12).map((x) => <li key={x}>{x}</li>)}{changes.length > 12 && <li>And {changes.length - 12} more.</li>}</ul>
            <button className="main" onClick={replan}>Plan again on the newer export</button>
          </>}
          {run.run.sites.map((s) => (
            <div key={s.site} className={`run ${s.failure ? "bad" : "good"}`}>
              <h3>{s.site} <span className={`tag ${s.failure ? "bad" : "good"}`}>{s.result === "passed" ? "Passed" : s.result === "rolled back" ? "Rolled back" : "Not in the plan"}</span></h3>
              {s.failure && <p>{s.failure}{s.result === "rolled back" && " Every permission on this site is back to how it was before the change."}</p>}
              {s.steps.length > 0 && <ol>{s.steps.map((x, i) => <li key={i} className={x.done ? "" : "muted"}>{x.text}<span className="hint">{x.note}</span></li>)}</ol>}
            </div>
          ))}
        </section>
      )}

      <section>
        <h2>Hand over</h2>
        <div className="row">
          <button className="main" disabled={!ready} onClick={() => save("site-access-change.ps1", ps)}>Download the change script</button>
          <button onClick={() => save("site-access-change-record.md", doc())}>Download the change record</button>
        </div>
        <p className="muted">{ready ? "Each step in the script carries its own undo. Run it with -WhatIf first. It has not been run against a real tenant."
          : "The script is held back until the plan passes a rehearsal on the newest export. The record says where the plan stands."}</p>
        {ready && <details><summary>Read the script</summary><pre>{ps}</pre></details>}
        <h3>Tests after the change</h3>
        <p className="muted">{TEST_NOTE}</p>
        {planned.map((v) => {
          const x = tests(tenant, { site: v.name, e: v.chosen, stopgapFor: v.stopgapFor }, v.advice.today);
          return x.length ? <div key={v.name}><p><b>{v.name}</b></p><ul>{x.map((y) => <li key={y}>{y}</li>)}</ul></div> : null;
        })}
      </section>
    </>
  );
}
