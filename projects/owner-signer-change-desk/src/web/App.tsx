import { useEffect, useState } from "react";
import { BUSINESS, KIND_LABEL, nameOf, partyById, type State } from "../shared/model";
import { showBps } from "../shared/ownership";
import { PARTNERS, type Partner } from "../shared/partners";
import { phaseOf } from "../shared/phase";
import { planFor, type Plan, type Task } from "../shared/plan";
import { act, ApiError, saveEdit, useApplication, type Where } from "./api";
import { BusinessForm, OwnersForm, PasteForm, PersonForm } from "./forms";
import { ConsequenceList, Panel, Problem } from "./parts";
import { SignDocument } from "./Sign";

type Open = { kind: "business" | "paste" } | { kind: "person" | "owners" | "sign"; id: string } | null;
/** The one thing to press now, in the words on the button. */
function nextStep(plan: Plan, phase: string): string {
  if (phase === "open") return "press a name, change something and press Save change.";
  if (plan.issues.length) return "clear what is marked Blocks below.";
  const task = plan.tasks.find((t) => t.status !== "done" && !t.missing.length) ?? plan.tasks.find((t) => t.status !== "done");
  if (!task) return `press ${phase === "applying" ? "Submit application" : "Submit change"}.`;
  const checked = task.kind === "identity" || task.kind === "business";
  if (task.missing.length) return `add the missing details for "${task.title}".`;
  if (task.status === "failed" && task.note.startsWith("The name")) return `press Edit details for "${task.title}".`;
  return `press ${checked ? (task.status === "failed" ? "Try again" : "Run check") : "Review and sign"} for "${task.title}".`;
}
const day = (iso: string) => new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric" });

function People({ state, plan, partner, open }: { state: State; plan: Plan; partner: Partner; open: (o: Open) => void }) {
  const { app } = state;
  const line = showBps(partner.thresholdBps);
  const nonprofit = app.business.type === "Nonprofit";
  const direct = (id: string) => app.holdings.find((h) => h.owner === id && h.of === BUSINESS)?.bps ?? 0;
  const others = [...new Set([...(app.controlPerson ? [app.controlPerson] : []), ...app.signers])].filter((id) => !plan.trace.people.some((p) => p.id === id));
  const idle = app.parties.filter((p) => p.kind === "person" && !others.includes(p.id) && !plan.trace.people.some((q) => q.id === p.id));
  const roles = (id: string) => [app.controlPerson === id && "Control person", app.signers.includes(id) && "Signer"].filter(Boolean).join(", ");
  return (
    <section id="people" className="box">
      <header className="flex flex-wrap items-center justify-between gap-2 px-5 pt-4">
        <h2 className="text-lg font-semibold">Who must be identified</h2>
        <button className="btn" onClick={() => open({ kind: "person", id: "new" })}>Add person</button>
      </header>
      <p className="px-5 pb-2 text-sm text-quiet">
        {nonprofit ? "A nonprofit has no owners to identify. Only the control person and signers are checked." : `${partner.name} asks for every person with ${line} or more, counted through every company in between.`}
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="text-quiet"><tr><th className="px-5 py-1.5 font-medium">Person</th><th className="px-2 py-1.5 font-medium whitespace-nowrap">Real share</th><th className="px-5 py-1.5 font-medium">Why</th></tr></thead>
          <tbody>
            {plan.trace.people.map((p) => {
              const owner = p.qualifies && !nonprofit;
              const hidden = owner && direct(p.id) < partner.thresholdBps;
              return (
                <tr key={p.id} className={`border-t border-line align-top ${hidden ? "bg-warn-soft" : ""}`}>
                  <td className="px-5 py-2"><button className="link text-left" onClick={() => open({ kind: "person", id: p.id })}>{p.name}</button><div className="text-xs text-quiet">{roles(p.id)}</div></td>
                  <td className="px-2 py-2 font-semibold tabular-nums">{p.percent}</td>
                  <td className="min-w-52 px-5 py-2">
                    <div>{p.because}</div>
                    {hidden ? <b className="text-warn">Over {line} only when companies are counted. A form that reads one level misses this owner.</b> : <span className="text-quiet">{owner ? `Owner at ${line} or more` : roles(p.id) ? "Checked for the role" : "Not needed"}</span>}
                  </td>
                </tr>
              );
            })}
            {others.map((id) => (
              <tr key={id} className="border-t border-line align-top">
                <td className="px-5 py-2"><button className="link text-left" onClick={() => open({ kind: "person", id })}>{nameOf(app, id)}</button><div className="text-xs text-quiet">{roles(id)}</div></td>
                <td className="px-2 py-2 text-quiet">0%</td>
                <td className="px-5 py-2 text-quiet">Checked for the role</td>
              </tr>
            ))}
            {idle.map((p) => (
              <tr key={p.id} className="border-t border-line align-top">
                <td className="px-5 py-2"><button className="link text-left" onClick={() => open({ kind: "person", id: p.id })}>{p.name}</button></td>
                <td className="px-2 py-2 text-quiet">0%</td>
                <td className="px-5 py-2 text-quiet">On file, with no share and no role. Not needed</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function OwnershipTable({ state, plan, open }: { state: State; plan: Plan; open: (o: Open) => void }) {
  const { app } = state;
  const canOpen = (id: string) => ["company", "trust"].includes(partyById(app, id)?.kind ?? "");
  return (
    <section className="box">
      <header className="flex flex-wrap items-center justify-between gap-2 px-5 pt-4 pb-2">
        <h2 className="text-lg font-semibold">Ownership table</h2>
        <div className="flex flex-wrap gap-2">
          <button className="btn" onClick={() => open({ kind: "paste" })}>Paste a cap table</button>
          <button className="btn" onClick={() => open({ kind: "owners", id: BUSINESS })}>Edit owners</button>
        </div>
      </header>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="text-quiet"><tr><th className="px-5 py-1.5 font-medium">Holder</th><th className="px-2 py-1.5 font-medium">Holds</th><th className="px-5 py-1.5 font-medium">Of the business</th></tr></thead>
          <tbody>
            {plan.trace.rows.map((r, i) => (
              <tr key={i} className="border-t border-line align-top">
                <td className="py-2 pr-2" style={{ paddingLeft: `${1.25 + Math.min(r.depth, 6) * 1.25}rem` }}>
                  {nameOf(app, r.owner)}
                  {partyById(app, r.owner)!.kind !== "person" && <span className="text-xs text-quiet"> {KIND_LABEL[partyById(app, r.owner)!.kind]}</span>}
                  {r.repeated && <span className="text-xs text-quiet">, owners listed above</span>}
                  {canOpen(r.owner) && !r.repeated && <div><button className="link" onClick={() => open({ kind: "owners", id: r.owner })}>Edit its owners</button></div>}
                </td>
                <td className="px-2 py-2 tabular-nums">{showBps(r.bps)}</td>
                <td className="px-5 py-2 tabular-nums">{r.effective}</td>
              </tr>
            ))}
            {plan.trace.rows.length === 0 && <tr><td colSpan={3} className="px-5 py-3 text-quiet">No owner is listed.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  );
}

const TAG = { todo: ["New", "bg-warn-soft text-warn"], reopened: ["Reopened", "bg-warn-soft text-warn"], failed: ["Stopped", "bg-bad-soft text-bad"] } as const;

function OpenStep({ task, busy, onCheck, open }: { task: Task; busy: boolean; onCheck: () => void; open: (o: Open) => void }) {
  const [label, tone] = TAG[task.status as keyof typeof TAG];
  const checked = task.kind === "identity" || task.kind === "business";
  const edit = () => open(task.kind === "business" ? { kind: "business" } : { kind: "person", id: task.who! });
  return (
    <li className="space-y-1.5 border-t border-line px-5 py-3">
      <div className="flex flex-wrap items-center gap-2"><span className={`tag ${tone}`}>{label}</span><h3 className="font-semibold break-words">{task.title}</h3></div>
      <p className="text-sm text-quiet">{task.because}</p>
      {task.changes.map((c) => <p key={c} className="text-sm break-words"><b>Changed since:</b> {c}</p>)}
      {task.note && <p role="alert" className="text-sm text-bad">{task.note}</p>}
      {task.missing.length > 0 ? (
        <p className="text-sm">Missing: {task.missing.join(", ")}. {checked && <button className="link" onClick={edit}>Add details</button>}</p>
      ) : checked ? (
        <div className="flex flex-wrap gap-2">
          {!task.note.startsWith("The name") && <button className="btn btn-main" disabled={busy} onClick={onCheck}>{busy ? "Asking the provider" : task.status === "failed" ? "Try again" : "Run check"}</button>}
          {task.status === "failed" && <button className="btn" onClick={edit}>Edit details</button>}
        </div>
      ) : (
        <button className="btn btn-main" onClick={() => open({ kind: "sign", id: task.id })}>Review and sign</button>
      )}
    </li>
  );
}

function Steps({ plan, busy, onCheck, open }: { plan: Plan; busy: string; onCheck: (id: string) => void; open: (o: Open) => void }) {
  const left = plan.tasks.filter((t) => t.status !== "done");
  const good = plan.tasks.filter((t) => t.status === "done");
  return (
    <section id="steps" className="box" aria-label="Steps">
      <h2 className="px-5 pt-4 pb-2 text-lg font-semibold">Left to do: {left.length + plan.issues.length}</h2>
      <ul>
        {plan.issues.map((i) => (
          <li key={i.text} className="space-y-1 border-t border-line px-5 py-3 text-sm">
            <span className="tag bg-bad-soft text-bad">Blocks</span> {i.text}{" "}
            {i.fix && <button className="link" onClick={() => open({ kind: i.fix!.kind === "holdings" ? "owners" : "person", id: i.fix!.id })}>{i.fix.kind === "holdings" ? "Name them" : "Open"}</button>}
          </li>
        ))}
        {left.map((t) => <OpenStep key={t.id} task={t} busy={busy === t.id} onCheck={() => onCheck(t.id)} open={open} />)}
      </ul>
      <h2 className="border-t border-line px-5 pt-3 pb-1 font-semibold text-good">Still good: {good.length}</h2>
      <ul className="px-5 pb-3 text-sm">
        {good.map((t) => (
          <li key={t.id} className="flex justify-between gap-3 py-1"><span className="min-w-0 break-words">{t.title}</span><span className="shrink-0 text-quiet">{t.kind === "identity" || t.kind === "business" ? "Passed" : "Signed"} {day(t.proof!.at)}</span></li>
        ))}
      </ul>
      {plan.unneeded.length > 0 && <p className="border-t border-line px-5 py-3 text-sm text-quiet">No longer needed, kept on file: {plan.unneeded.map((p) => p.title).join("; ")}</p>}
    </section>
  );
}

export function App({ sid, partnerId, onPartner }: { sid: string; partnerId: string; onPartner: (id: string) => void }) {
  const where: Where = { sid, partner: partnerId };
  const partner = PARTNERS[partnerId];
  const { state, error, run } = useApplication(where);
  const [panel, setPanel] = useState<Open>(null);
  // An open form is a step in the browser's history, so Back closes it and does not leave the page.
  const openPanel = (o: Open) => {
    if (!panel) history.pushState({ panel: true }, "");
    setPanel(o);
  };
  const close = () => {
    setPanel(null);
    if ((history.state as { panel?: boolean } | null)?.panel) history.back();
  };
  useEffect(() => {
    const back = () => setPanel(null);
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, []);
  const [busy, setBusy] = useState("");
  const [problem, setProblem] = useState("");
  const [copied, setCopied] = useState(false);
  useEffect(() => setCopied(false), [panel]);

  const attempt = async (name: string, path: string, body?: object) => {
    setBusy(name);
    setProblem("");
    try {
      await run(act(where, path, body));
    } catch (e) {
      if (!(e instanceof ApiError)) throw e;
      if (!["provider-timeout", "mismatch"].includes(e.problem.error)) setProblem(e.problem.message);
    } finally {
      setBusy("");
    }
  };

  const plan = state && planFor(state, partner);
  const phase = state && phaseOf(state);
  const left = plan ? plan.issues.length + plan.tasks.filter((t) => t.status !== "done").length : 0;
  const signing = plan && panel?.kind === "sign" ? plan.tasks.find((t) => t.id === panel.id) : undefined;
  const link = signing && `${location.origin}/sign?${new URLSearchParams({ s: sid, p: partnerId, t: signing.id })}`;
  const onSave = (edit: Parameters<typeof saveEdit>[1]) => run(saveEdit(where, edit));

  return (
    <>
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-2.5">
          <p className="font-heading text-lg font-bold text-brand">{partner.name} <span className="font-sans text-sm font-normal text-quiet">business accounts</span></p>
          <div className="flex w-full min-w-0 items-center gap-2 text-sm sm:w-auto">
            <label htmlFor="partner" className="text-quiet max-sm:sr-only">Partner build</label>
            <select id="partner" className="field flex-1 sm:w-auto" value={partnerId} onChange={(e) => { onPartner(e.target.value); }}>
              {Object.values(PARTNERS).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
            <button className="btn shrink-0" disabled={busy !== ""} onClick={() => attempt("reset", "/reset")}>Reset sample data</button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-4 px-4 py-5">
        {!state || !plan ? (
          error ? <Problem>{error.message}</Problem> : <p>Opening the application</p>
        ) : (
          <>
            <div className="text-sm sm:text-base">
              <p>For a partner's account team: change the owners or signers of a business account and redo only the checks and signatures that no longer hold.</p>
              <p><b>Next:</b> <a className="link text-[length:inherit]" href={phase === "open" ? "#people" : "#steps"}>{nextStep(plan, phase!)}</a></p>
            </div>
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div className="min-w-0">
                <p className="text-sm text-quiet break-words">
                  {state.app.business.legalName}, {phase === "applying" ? "application to open a business account" : phase === "open" ? `account open since ${day(state.submitted!.at)}` : "change to an open account"}{" "}
                  <button className="link" onClick={() => openPanel({ kind: "business" })}>Edit business</button>
                </p>
                <h1 className="text-2xl font-bold sm:text-3xl">
                  {phase === "open" ? "Account open. Any edit here starts a change." : left ? `Changed after signing: ${left} ${left === 1 ? "step" : "steps"} left, ${plan.tasks.filter((t) => t.status === "done").length} still good` : "In good order. Ready to submit."}
                </h1>
              </div>
              <div className="flex flex-wrap gap-2">
                {phase === "changing" && <button className="btn" disabled={busy !== ""} onClick={() => attempt("discard", "/discard")}>Discard change</button>}
                {phase !== "open" && <button className="btn btn-main" disabled={!plan.ready || busy !== ""} onClick={() => attempt("submit", "/submit")}>{phase === "applying" ? "Submit application" : "Submit change"}</button>}
              </div>
            </div>
            {phase === "changing" && <p className="text-sm">The account keeps running on the details submitted on {day(state.submitted!.at)} until this change is submitted.</p>}
            {(problem || error) && <Problem>{problem || error!.message}</Problem>}

            {state.lastChange && (
              <section className="box grid gap-x-8 gap-y-3 border-l-4 border-l-brand px-5 py-4 md:grid-cols-[2fr_3fr]" aria-live="polite">
                <div className="min-w-0">
                  <h2 className="mb-1 font-semibold">Last change, by {state.lastChange.by}</h2>
                  <ul className="text-sm">{state.lastChange.what.map((w) => <li key={w} className="break-words">{w}</li>)}</ul>
                </div>
                <div className="min-w-0"><h2 className="mb-1 font-semibold">What it did</h2><ConsequenceList result={state.lastChange.result} /></div>
              </section>
            )}

            <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
              <div className="space-y-4 max-lg:order-2">
                <People state={state} plan={plan} partner={partner} open={openPanel} />
                <OwnershipTable state={state} plan={plan} open={openPanel} />
              </div>
              <Steps plan={plan} busy={busy} onCheck={(taskId) => attempt(taskId, "/check", { taskId })} open={openPanel} />
            </div>

            <section className="box px-5 py-4">
              <h2 className="mb-1 font-semibold">History</h2>
              <ol className="space-y-1 text-sm">{state.log.map((l, i) => <li key={i} className="break-words"><span className="text-quiet">{day(l.at)}, {l.by}:</span> {l.text}</li>)}</ol>
            </section>
            <p className="text-xs text-quiet">All businesses and people are invented. The identity provider is a test double inside this app. Rules are simplified and are not compliance advice.</p>

            {panel?.kind === "business" && <BusinessForm {...{ state, partner, onSave }} onClose={close} />}
            {panel?.kind === "paste" && <PasteForm {...{ state, partner, onSave }} onClose={close} />}
            {panel?.kind === "person" && <PersonForm {...{ state, partner, onSave }} id={panel.id} onClose={close} />}
            {panel?.kind === "owners" && <OwnersForm {...{ state, partner, onSave }} of={panel.id} onClose={close} />}
            {panel?.kind === "sign" && (
              <Panel title={signing?.title ?? "Document"} hint="You sign exactly what is shown here." onClose={close}>
                {signing ? (
                  <div className="space-y-4">
                    <SignDocument where={where} task={signing} state={state} run={run} onSigned={close} />
                    {signing.status !== "done" && !signing.missing.length && (
                      <p className="text-sm text-quiet">
                        On another device: <button className="link" onClick={() => navigator.clipboard?.writeText(link!).then(() => setCopied(true), () => undefined)}>{copied ? "Link copied" : "Copy signing link"}</button> or <a className="link" href={link} target="_blank" rel="noreferrer">open it in a new tab</a>.
                      </p>
                    )}
                  </div>
                ) : <Problem>This document is no longer needed. The application has changed.</Problem>}
              </Panel>
            )}
          </>
        )}
      </main>
    </>
  );
}
