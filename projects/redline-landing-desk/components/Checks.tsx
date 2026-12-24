"use client";
import { useState } from "react";
import type { Finding, Status } from "@/lib/engine/types";
import type { VerdictView } from "@/lib/view";

export const STATUS: Record<Status, string> = {
  ready: "Can land", confirm: "Needs your decision", conflict: "Conflict", blocked: "Would break the contract", done: "Already in the contract",
};
const KEEP: Partial<Record<Finding["kind"], string>> = {
  sentence: "I have read the new sentence and it is right",
  figure: "The new figure is meant",
  duty: "That word is meant",
  term: "This is a name, not a term. Keep it",
  definition: "Defining it more than once is meant",
  place: "That place is right",
};

export interface Choice {
  id: string;
  name: string;
}
export interface Actions {
  land: (confirmed: string[]) => void;
  fix: (f: Finding, target?: string) => void;
  words: (clauseId: string, text: string) => void;
  dismiss: () => void;
}
interface Props {
  verdict: VerdictView;
  clauses: Choice[];
  terms: string[];
  busy: boolean;
  landLabel: string;
  act: Actions;
}

function Pick({ label, options, first, action, busy, onPick }: { label: string; options: Choice[]; first: string; action: string; busy: boolean; onPick: (id: string) => void }) {
  const [v, set] = useState(first);
  return (
    <div className="row">
      <label className="grow">{label}
        <select value={v} onChange={(e) => set(e.target.value)}>
          <option value="">Choose…</option>
          {options.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
        </select>
      </label>
      <button type="button" disabled={busy || !v} onClick={() => onPick(v)}>{action}</button>
    </div>
  );
}

/** Everything the checks found about one redline, each with the way out of it. */
export function Checks({ verdict: v, clauses, terms, busy, landLabel, act }: Props) {
  const [yes, setYes] = useState<string[]>([]);
  const [draft, setDraft] = useState<{ id: string; text: string } | null>(null);
  const open = v.findings.filter((f) => f.level !== "confirm" || !yes.includes(f.key));

  return (
    <>
      {v.status === "ready" && !v.moved.length && !v.followed.length && <p>The wording is where it was, its references and terms hold, and no figure or word like “shall” or “not” changes unasked.</p>}
      {v.status === "done" && <p>Someone already made this change. There is nothing to land.</p>}

      {v.moved.map((m) => (
        <section className="note" key={m.drafted}>
          <h4>Reference corrected: clause {m.drafted} is now clause {m.now}</h4>
          <p>The redline means “{m.means}”.</p>
          <p>{m.wouldHit ? <>Landed as drafted, it would cite clause {m.drafted}, which today reads “{m.wouldHit}”.</> : <>Landed as drafted, it would cite a clause {m.drafted} that is not there.</>}</p>
        </section>
      ))}

      {v.findings.map((f) => (
        <section className={`finding ${f.level}`} key={f.key}>
          <h4>{f.title}</h4>
          {f.versions ? f.versions.map((x, i) => (
            <dl className="three" key={i}>
              <dt>Drafted on</dt><dd>{x.drafted || "(nothing)"}</dd>
              <dt>Contract now</dt><dd>{x.now || "(taken out)"}</dd>
              <dt>Redline</dt><dd>{x.redline || "(taken out)"}</dd>
            </dl>
          )) : <p>{f.detail}</p>}
          {f.since && <p className="since">{f.since}</p>}
          {f.fix?.kind === "take" && (
            <div className="row">
              <button type="button" disabled={busy} onClick={() => act.fix(f)}>Use the redline’s wording</button>
              <button type="button" disabled={busy} onClick={act.dismiss}>Keep the contract’s wording</button>
            </div>
          )}
          {f.fix?.kind === "requote" && <button type="button" disabled={busy} onClick={() => act.fix(f)}>Change “{f.fix.wording}” instead</button>}
          {f.fix?.kind === "figure" && <button type="button" disabled={busy} onClick={() => act.fix(f)}>Put {f.fix.removed} back</button>}
          {f.fix?.kind === "repoint" && (
            <Pick label="Point it to" options={clauses.filter((c) => f.fix?.kind === "repoint" && c.id !== f.fix.fromId)} first="" action="Re-point" busy={busy} onPick={(id) => act.fix(f, id)} />
          )}
          {f.fix?.kind === "term" && terms.length > 0 && (
            <Pick label="Defined term" options={terms.map((t) => ({ id: t, name: t }))} first={f.fix.suggestion} action="Use this term" busy={busy} onPick={(t) => act.fix(f, t)} />
          )}
          {f.level === "confirm" && (
            <label className="tick">
              <input type="checkbox" checked={yes.includes(f.key)} onChange={(e) => setYes(e.target.checked ? [...yes, f.key] : yes.filter((k) => k !== f.key))} />
              {KEEP[f.kind] ?? "I have checked this"}
            </label>
          )}
        </section>
      ))}

      {v.followed.length > 0 && (
        <section className="note">
          <h4>{v.followed.length === 1 ? "One other reference follows" : `${v.followed.length} other references follow`}</h4>
          <ul>{v.followed.map((f, i) => <li key={i}>Clause {f.number}: <del>{f.before}</del> <ins>{f.after}</ins></li>)}</ul>
        </section>
      )}

      {draft && (
        <form className="words" onSubmit={(e) => { e.preventDefault(); act.words(draft.id, draft.text); setDraft(null); }}>
          <label>Wording after landing
            <textarea rows={6} maxLength={20000} value={draft.text} onChange={(e) => setDraft({ ...draft, text: e.target.value })} />
          </label>
          <div className="row">
            <button type="submit" disabled={busy || !draft.text.trim()}>Check this wording</button>
            <button type="button" className="quiet" onClick={() => setDraft(null)}>Cancel</button>
          </div>
        </form>
      )}

      <div className="row end">
        <button type="button" className="main" disabled={busy || open.length > 0 || v.status === "done"} onClick={() => act.land(yes)}>{landLabel}</button>
        {!draft && v.editable.map((e) => (
          <button type="button" key={e.id} disabled={busy} onClick={() => setDraft({ id: e.id, text: e.text })}>Write it yourself{v.editable.length > 1 ? ` (${e.number})` : ""}</button>
        ))}
        <button type="button" className="quiet" disabled={busy} onClick={act.dismiss}>Dismiss</button>
      </div>
      {open.length > 0 && v.status !== "done" && <p className="hint">Landing opens when {open.length === 1 ? "the point above is" : `the ${open.length} points above are`} settled.</p>}
    </>
  );
}
