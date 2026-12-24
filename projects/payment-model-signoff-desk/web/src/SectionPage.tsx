import { useEffect, useRef, useState } from 'react';
import { useApolloClient } from '@apollo/client/react';
import { Alert, Button, Label } from '@trussworks/react-uswds';
import { useRole } from './App';
import { saidWrong } from './client';
import { SaveAnswerDocument, SignOffDocument } from './generated';
import type { SaveAnswerMutation } from './generated';
import { Checks, StatusTag, ValueInput } from './parts';
import { link } from './route';
import type { Answer, Plan } from './text';
import { colleagueValue } from './text';

export function SectionPage({ plan, sectionId, refresh }: { plan: Plan; sectionId: string; refresh: () => Promise<void> }) {
  const client = useApolloClient();
  const s = plan.sections.find((x) => x.sectionId === sectionId);
  const [role, rolePicker] = useRole();
  const [note, setNote] = useState<{ type: 'success' | 'error'; lines: string[] } | null>(null);
  const [busy, setBusy] = useState(false);
  if (!s) return <><h1 tabIndex={-1}>There is no such section</h1><p><a href={link(plan.id)}>Back to the sign-offs</a></p></>;

  async function sign() {
    if (busy || !s) return;
    setBusy(true);
    try {
      const { data } = await client.mutate({ mutation: SignOffDocument, variables: { planId: plan.id, sectionId, seenRevision: plan.revision } });
      const r = data!.signOff;
      if (r.__typename === 'Refused') { setNote({ type: 'error', lines: ['Not signed off.', ...r.reasons] }); await refresh(); }
      else setNote({ type: 'success', lines: [`${s.name} is signed off by the ${s.lead}.`] });
    } catch (e) { setNote({ type: 'error', lines: [saidWrong(e)] }); } finally { setBusy(false); }
  }

  return (
    <>
      <p><a href={link(plan.id)}>Back to the sign-offs</a></p>
      <h1 tabIndex={-1}>{s.name}</h1>
      <p><StatusTag status={s.status} /> <span className="small">{plan.name}. Signed off by the {s.lead}.</span></p>
      {s.moved.length > 0 && s.status !== 'HOLDS' && (
        <Alert type="warning">
          <strong className="row">Moved since the sign-off</strong>
          {s.moved.map((m) => <span key={m.label} className="row">{m.label}: {m.was} then, {m.now} now, set by the {m.changedBy}.</span>)}
        </Alert>
      )}
      <div className="two">
        <section aria-labelledby="answers">
          <h2 id="answers">Answers</h2>
          {rolePicker}
          {s.answers.map((a) => <AnswerForm key={a.id} plan={plan} answer={a} role={role} />)}
        </section>
        <section aria-labelledby="checks">
          <h2 id="checks">Checks this sign-off rests on</h2>
          <Checks checks={s.checks} />
          <div role="status" aria-live="polite">
            {note && <Alert type={note.type} slim>{note.lines.map((l) => <span key={l} className="row">{l}</span>)}</Alert>}
          </div>
          {s.status === 'HOLDS' ? <p>The {s.lead} has signed, and nothing the sign-off rests on has moved.</p> : (
            <Button type="button" onClick={sign}>{s.status === 'CONFIRM' ? 'Confirm' : 'Sign off'} {s.name}</Button>
          )}
        </section>
      </div>
    </>
  );
}

type Conflict = Extract<SaveAnswerMutation['saveAnswer'], { __typename: 'AnswerConflict' }>;

/** draft remembers the revision that was on screen when typing began, not the newest one. */
export function AnswerForm({ plan, answer, role }: { plan: Plan; answer: Answer; role: string }) {
  const client = useApolloClient();
  const [draft, setDraft] = useState<{ value: string; seen: number } | null>(null);
  const [conflict, setConflict] = useState<Conflict | null>(null);
  const [said, setSaid] = useState<{ bad: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (conflict) box.current?.focus(); }, [conflict]);
  const field = `a-${answer.questionId}`;

  async function send(value: string, seen: number) {
    if (busy) return;
    setBusy(true);
    setSaid(null);
    try {
      const { data } = await client.mutate({ mutation: SaveAnswerDocument, variables: { planId: plan.id, questionId: answer.questionId, value, expectedRevision: seen, as: role } });
      const r = data!.saveAnswer;
      if (r.__typename === 'InvalidAnswer') { setSaid({ bad: true, text: r.message }); return; }
      if (r.__typename === 'AnswerConflict') { setConflict(r); return; }
      setConflict(null);
      setDraft(null);
      const e = r.plan.revision === plan.revision ? undefined : r.plan.events[0];
      setSaid({ bad: false, text: e?.withdrew.length ? `Saved. Sign-offs withdrawn: ${e.withdrew.join(', ')}.` : 'Saved.' });
    } catch (e) { setSaid({ bad: true, text: saidWrong(e) }); } finally { setBusy(false); }
  }

  /** A real save under another name that this screen is not told about, as if from another browser. */
  async function rehearse() {
    if (busy || !draft) return;
    setBusy(true);
    try {
      await client.mutate({
        mutation: SaveAnswerDocument, fetchPolicy: 'no-cache',
        variables: { planId: plan.id, questionId: answer.questionId, value: colleagueValue(answer, draft.value), expectedRevision: answer.revision, as: role === 'Model lead' ? 'Timeline lead' : 'Model lead' },
      });
      setSaid({ bad: false, text: 'A colleague has just saved a different answer here. Now press Save.' });
    } catch (e) { setSaid({ bad: true, text: saidWrong(e) }); } finally { setBusy(false); }
  }

  const keepTheirs = async () => {
    setConflict(null);
    setDraft(null);
    setSaid({ bad: false, text: 'Kept the answer of your colleague.' });
    await client.refetchQueries({ include: ['OnePlan'] });
  };

  return (
    <form className={`answer ${answer.needed ? '' : 'spare'}`} noValidate onSubmit={(e) => {
      e.preventDefault();
      if (!draft) return;
      // A half-typed date reaches the page as an empty text, which would save as blank.
      const typed = e.currentTarget.elements.namedItem(field) as HTMLInputElement;
      if (typed.validity.badInput) { setSaid({ bad: true, text: 'The date is not finished. Fill in day, month and year, or press Cancel.' }); return; }
      void send(draft.value, draft.seen);
    }}>
      <Label htmlFor={field}>{answer.label}</Label>
      <p id={`${field}-hint`} className="small">
        {!answer.needed ? `Not needed for this plan. ${answer.hint}` : answer.readBy.length ? `Also read by ${answer.readBy.join(', ')}.` : 'No other section reads this.'}
      </p>
      <ValueInput id={field} answer={answer} value={draft?.value ?? answer.value} describedBy={`${field}-hint ${field}-said`} invalid={said?.bad}
        onChange={(value) => { setSaid(null); setDraft(value === answer.value && !conflict ? null : { value, seen: draft?.seen ?? answer.revision }); }} />
      {draft && !conflict && (
        <div className="line">
          <Button type="submit">Save</Button>
          <Button type="button" unstyled onClick={() => { setDraft(null); setSaid(null); }}>Cancel</Button>
          <Button type="button" unstyled onClick={rehearse}>Rehearse a clash: let a colleague save first</Button>
        </div>
      )}
      {conflict && (
        <div ref={box} tabIndex={-1} role="alert" className="clash">
          <p><strong>Not saved yet. Two people changed {conflict.label}.</strong></p>
          <p>The {conflict.changedBy} saved <strong>{conflict.theirs}</strong> while you were typing. You typed <strong>{conflict.yours}</strong>.</p>
          <div className="line">
            <Button type="button" onClick={keepTheirs}>Keep {conflict.theirs}</Button>
            <Button type="button" outline onClick={() => send(conflict.yourValue, conflict.theirRevision)}>Save {conflict.yours} instead</Button>
          </div>
        </div>
      )}
      <p id={`${field}-said`} aria-live="polite" className={said?.bad ? 'said bad' : 'said'}>{said?.text}</p>
    </form>
  );
}
