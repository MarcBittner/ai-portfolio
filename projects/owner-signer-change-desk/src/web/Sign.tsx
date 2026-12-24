import { useState } from "react";
import { type Fact, type State } from "../shared/model";
import { PARTNERS } from "../shared/partners";
import { diffFacts, planFor, sameFacts, type Task } from "../shared/plan";
import { ApiError, saveEdit, sign, useApplication, type Where } from "./api";
import { Problem } from "./parts";

const STATEMENT: Record<string, string> = {
  certificate: "I certify that the people below are all the owners who must be named, and the person who controls the business.",
  resolution: "I confirm that the people below may act for the business on this account.",
  agreement: "I accept this agreement on behalf of the business.",
};

function Facts({ facts }: { facts: Fact[] }) {
  const groups = [...new Set(facts.map((f) => f.group?.label ?? ""))];
  return (
    <div className="space-y-3">
      {groups.map((g) => (
        <section key={g}>
          {g && <h4 className="font-semibold">{g}</h4>}
          <dl className="text-sm">
            {facts.filter((f) => (f.group?.label ?? "") === g).map((f) => (
              <div key={f.key} className="grid grid-cols-[9.5rem_minmax(0,1fr)] gap-2 border-b border-line py-1">
                <dt className="text-quiet">{f.label}</dt>
                <dd className="break-words">{f.value || "none"}</dd>
              </div>
            ))}
          </dl>
        </section>
      ))}
    </div>
  );
}

/** Shows one version of a document and signs that version, or none. */
export function SignDocument({ where, task, state, run, onSigned }: { where: Where; task: Task; state: State; run: (w: Promise<State>) => Promise<State>; onSigned?: () => void }) {
  const [read, setRead] = useState(task.facts);
  const [refused, setRefused] = useState("");
  const [colleague, setColleague] = useState("");
  const [busy, setBusy] = useState(false);
  const signer = state.app.parties.find((p) => p.id === task.who)?.name ?? "";
  const moved = !sameFacts(read, task.facts);

  if (task.missing.length) return <Problem>Add first: {task.missing.join(", ")}.</Problem>;
  if (task.status === "done" && !moved)
    return <p role="status" className="rounded-box bg-good-soft px-3 py-2 text-sm text-good">Signed by {signer}. Reference {task.proof!.ref}. It covers exactly the facts shown at signing.</p>;

  const press = async () => {
    setBusy(true);
    setRefused("");
    setColleague("");
    try {
      await run(sign(where, task.id, read));
      onSigned?.();
    } catch (e) {
      if (!(e instanceof ApiError)) throw e;
      setRefused(e.problem.message);
    } finally {
      setBusy(false);
    }
  };
  const owner = task.kind === "certificate" ? planFor(state, PARTNERS[where.partner]).trace.people.find((p) => p.qualifies && p.id !== task.who) : undefined;
  const meanwhile = async () => {
    const address = `${10 + (state.rev % 80)} Quay Street, Lewes, DE`;
    try {
      // The answer is not shown here on purpose: this page must behave like one that was left open.
      await saveEdit(where, { kind: "person", id: owner!.id, set: { address }, was: {} }, "Colleague");
      setColleague(`A colleague has just corrected the address of ${owner!.name} in another session. The text on this page is now old. Sign it and see.`);
    } catch (e) {
      setColleague((e as Error).message);
    }
  };

  return (
    <div className="space-y-4">
      <p>{STATEMENT[task.kind]}</p>
      <Facts facts={read} />
      {moved ? (
        <section role="alert" className="space-y-2 rounded-box border border-warn bg-warn-soft px-4 py-3 text-sm">
          <h4 className="font-semibold">{refused || "This document changed after you opened it."}</h4>
          <ul className="list-disc space-y-1 pl-5 break-words">{diffFacts(read, task.facts).map((c) => <li key={c}>{c}</li>)}</ul>
          <button type="button" className="btn" onClick={() => { setRead(task.facts); setRefused(""); }}>Show the new version</button>
        </section>
      ) : (
        <>
          {refused && <Problem>{refused}</Problem>}
          {colleague && <p role="status" className="rounded-box bg-warn-soft px-3 py-2 text-sm text-warn">{colleague}</p>}
          <button type="button" className="btn btn-main" disabled={busy} onClick={press}>Sign as {signer}</button>
          {owner && !colleague && (
            <p className="border-t border-line pt-3 text-sm text-quiet">
              Test the hard case: <button type="button" className="link" onClick={meanwhile}>let a colleague edit {owner.name} now</button>, then sign.
            </p>
          )}
        </>
      )}
    </div>
  );
}

/** The page a signer opens from a link, on any device. */
export function SignPage({ where, taskId }: { where: Where; taskId: string }) {
  const { state, error, run } = useApplication(where, false);
  const partner = PARTNERS[where.partner];
  const task = state && planFor(state, partner).tasks.find((t) => t.id === taskId);
  return (
    <main className="mx-auto max-w-xl space-y-4 px-4 py-8">
      <p className="font-heading text-lg font-bold text-brand">{partner.name}</p>
      {!state && (error ? <Problem>{error.message}</Problem> : <p>Opening the document</p>)}
      {state && !task && <Problem>This document is no longer needed. The application has changed.</Problem>}
      {state && task && (
        <div className="box space-y-4 p-5">
          <h1 className="text-xl font-semibold">{task.title}</h1>
          <SignDocument where={where} task={task} state={state} run={run} />
        </div>
      )}
    </main>
  );
}
