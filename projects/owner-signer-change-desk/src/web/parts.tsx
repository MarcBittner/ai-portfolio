import * as Dialog from "@radix-ui/react-dialog";
import type { ReactNode } from "react";
import { applyEdit, EditError, type Conflict, type Edit } from "../shared/edits";
import type { Consequences, State } from "../shared/model";
import type { Partner } from "../shared/partners";
import { consequences } from "../shared/plan";

export function Panel({ title, hint, onClose, children }: { title: string; hint: string; onClose: () => void; children: ReactNode }) {
  return (
    <Dialog.Root open onOpenChange={(o) => !o && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-ink/40" />
        <Dialog.Content className="fixed inset-y-0 right-0 flex w-full max-w-xl flex-col bg-white shadow-xl">
          <div className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
            <div className="min-w-0">
              <Dialog.Title className="text-lg font-semibold break-words">{title}</Dialog.Title>
              <Dialog.Description className="text-sm text-quiet">{hint}</Dialog.Description>
            </div>
            <Dialog.Close className="btn shrink-0">Close</Dialog.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">{children}</div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export const Problem = ({ children }: { children: ReactNode }) => (
  <p role="alert" className="rounded-box bg-bad-soft px-3 py-2 text-sm break-words text-bad">{children}</p>
);

const GROUPS: [Exclude<keyof Consequences, "blocks">, string, string][] = [
  ["added", "New", "text-warn"],
  ["reopened", "Reopens", "text-warn"],
  ["restored", "Good again", "text-good"],
  ["dropped", "No longer needed", "text-quiet"],
];

export function ConsequenceList({ result }: { result: Consequences }) {
  const rows = GROUPS.flatMap(([key, label, tone]) => result[key].map((r) => ({ ...r, key, label, tone })));
  return (
    <ul className="space-y-1.5 text-sm">
      {result.blocks.map((b) => <li key={b} className="break-words"><b className="text-bad">Blocks submitting:</b> {b}</li>)}
      {rows.map((r) => (
        <li key={`${r.key}${r.id}`} className="break-words">
          <b className={r.tone}>{r.label}:</b> <span className="font-semibold">{r.title}.</span> <span className="text-quiet">{r.reason}</span>
        </li>
      ))}
      <li>
        <b className="text-good">Still good:</b> {result.kept.length} {result.kept.length === 1 ? "step" : "steps"}
        {rows.length + result.blocks.length === 0 && ". This asks nothing new of anyone."}
      </li>
    </ul>
  );
}

/** Why this edit cannot be saved, or nothing. The preview shows the same sentence. */
export function refusal(state: State, edit: Edit | null): string {
  if (!edit) return "";
  try {
    applyEdit(state.app, edit);
    return "";
  } catch (e) {
    if (!(e instanceof EditError)) throw e;
    return e.message;
  }
}

export function Preview({ state, edit, partner, waiting }: { state: State; edit: Edit | null; partner: Partner; waiting: string }) {
  let body: ReactNode = <p className="text-sm text-quiet">{waiting}</p>;
  const problem = refusal(state, edit);
  if (problem) body = <p className="text-sm text-bad">{problem}</p>;
  else if (edit) body = <ConsequenceList result={consequences(state, applyEdit(state.app, edit), partner)} />;
  return (
    <section aria-live="polite" className="rounded-box bg-brand-soft px-4 py-3">
      <h3 className="mb-1.5 font-semibold">If you save this</h3>
      {body}
    </section>
  );
}

export function ConflictBox({ conflicts, onMine, onTheirs }: { conflicts: Conflict[]; onMine: () => void; onTheirs: () => void }) {
  return (
    <section role="alert" className="space-y-2 rounded-box border border-warn bg-warn-soft px-4 py-3 text-sm">
      <h3 className="font-semibold">Someone else changed this while you had it open. Nothing was overwritten.</h3>
      {conflicts.map((c) => (
        <dl key={c.field} className="break-words">
          <dt className="font-semibold">{c.label}</dt>
          <dd>Theirs: {c.theirs}</dd>
          <dd>Yours: {c.yours}</dd>
        </dl>
      ))}
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn" onClick={onTheirs}>Take theirs</button>
        <button type="button" className="btn" onClick={onMine}>Save mine instead</button>
      </div>
    </section>
  );
}
