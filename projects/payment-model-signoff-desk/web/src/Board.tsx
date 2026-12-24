import { useEffect, useRef, useState } from 'react';
import { useApolloClient } from '@apollo/client/react';
import { Alert, Button, Label, Select, Table } from '@trussworks/react-uswds';
import { useRole } from './App';
import { saidWrong } from './client';
import { ChangeImpactDocument, SaveAnswerDocument, SendToClearanceDocument, SignOffDocument } from './generated';
import { StatusTag, ValueInput } from './parts';
import { link } from './route';
import type { Impact, Plan, Section } from './text';
import { at, impactHeadline, standing, threeMonthsEarlier } from './text';

type Preview = { impact: Impact; questionId: string; revision: number };
/** inPlace: the row that was pressed already shows the result, so the page must not scroll away from it. */
type Note = { type: 'success' | 'error' | 'warning'; lines: string[]; inPlace?: boolean };
type Place = 'form' | 'signoffs';

export function Board({ plan, refresh }: { plan: Plan; refresh: () => Promise<void> }) {
  const client = useApolloClient();
  const answers = plan.sections.flatMap((s) => s.answers);
  const startDate = answers.find((a) => a.questionId === 'perf_start')!;
  const [questionId, setQuestion] = useState('perf_start');
  const [value, setValue] = useState(() => threeMonthsEarlier(startDate.value));
  const [preview, setPreview] = useState<Preview | null>(null);
  const [note, setNote] = useState<(Note & { place: Place }) | null>(null);
  const [busy, setBusy] = useState(false);
  const [role, rolePicker] = useRole();
  const answer = answers.find((a) => a.questionId === questionId)!;
  const headline = useRef<HTMLHeadingElement>(null);
  const noteBox = useRef<HTMLDivElement>(null);

  useEffect(() => { if (preview) headline.current?.focus(); }, [preview]);
  useEffect(() => { if (note) noteBox.current?.focus({ preventScroll: note.inPlace }); }, [note]);

  // A preview worked out on an older plan would be a wrong promise, so it goes when the plan moves.
  const live = preview && preview.revision === plan.revision ? preview : null;

  async function act(place: Place, run: () => Promise<Note | null>) {
    if (busy) return;
    setBusy(true);
    try { const n = await run(); setNote(n && { ...n, place }); } catch (e) { setNote({ type: 'error', lines: [saidWrong(e)], place }); } finally { setBusy(false); }
  }

  const look = (v: string) => act('form', async () => {
    setPreview(null);
    const { data } = await client.query({ query: ChangeImpactDocument, variables: { planId: plan.id, questionId, value: v }, fetchPolicy: 'no-cache' });
    const r = data!.changeImpact;
    if (r.__typename === 'InvalidAnswer') return { type: 'error', lines: [r.message] };
    setPreview({ impact: r, questionId, revision: plan.revision });
    return null;
  });

  const save = (p: Preview) => act('form', async () => {
    const { data } = await client.mutate({
      mutation: SaveAnswerDocument,
      variables: { planId: plan.id, questionId: p.questionId, value: p.impact.value, expectedRevision: answer.revision, as: role },
    });
    const r = data!.saveAnswer;
    if (r.__typename === 'InvalidAnswer') return { type: 'error', lines: [r.message] };
    if (r.__typename === 'AnswerConflict') {
      await refresh();
      return { type: 'warning', lines: [`Not saved. The ${r.changedBy} set ${r.label} to ${r.theirs} in the meantime. Look at what your change touches once more.`] };
    }
    setPreview(null);
    const lost = r.plan.events[0]?.withdrew ?? [];
    return { type: 'success', lines: [`Saved: ${p.impact.label} is now ${p.impact.now}.`, lost.length ? `Sign-offs withdrawn: ${lost.join(', ')}. Each lead has to look again.` : 'Every sign-off that held still holds.'] };
  });

  const sign = (s: Section) => act('signoffs', async () => {
    const { data } = await client.mutate({ mutation: SignOffDocument, variables: { planId: plan.id, sectionId: s.sectionId, seenRevision: plan.revision } });
    const r = data!.signOff;
    if (r.__typename === 'Refused') {
      await refresh();
      return { type: 'error', lines: [`${s.name} was not signed off.`, ...r.reasons] };
    }
    return { type: 'success', lines: [`${s.name} is signed off by the ${s.lead}.`], inPlace: true };
  });

  const send = () => act('signoffs', async () => {
    const { data } = await client.mutate({ mutation: SendToClearanceDocument, variables: { planId: plan.id, seenRevision: plan.revision } });
    const r = data!.sendToClearance;
    if (r.__typename === 'Refused') {
      await refresh();
      return { type: 'error', lines: ['The plan was not sent to clearance.', ...r.reasons] };
    }
    return { type: 'success', lines: [`Package ${r.plan.packages[0]!.number} is sent. It keeps these answers even if the plan changes later.`] };
  });

  const said = (place: Place) => {
    const here = note?.place === place ? note : null;
    return (
      <div ref={here ? noteBox : undefined} tabIndex={-1} role="status" aria-live="polite">
        {here && <Alert type={here.type} slim>{here.lines.map((l) => <span key={l} className="row">{l}</span>)}</Alert>}
      </div>
    );
  };

  const stale = plan.sections.find((s) => s.status !== 'HOLDS' && s.moved.length > 0);
  const first = stale && `${stale.name} was signed when ${stale.moved[0]!.label} was ${stale.moved[0]!.was}. It is now ${stale.moved[0]!.now}.`;
  const breaks = live?.impact.sections.some((s) => s.broken.length > 0);
  return (
    <>
      <h1 tabIndex={-1}>One date moved. Whose sign-off still holds?</h1>
      <p className="lead">
        For the lead of a health payment model. Six people sign off parts of the plan before it goes to clearance. See whose sign-off a change would withdraw, before you save it.
      </p>
      <section aria-labelledby="try">
        <h2 id="try">Try a change before you save it</h2>
        <form className="line" onSubmit={(e) => { e.preventDefault(); void look(value); }}>
          <div className="field">
            <Label htmlFor="question">Answer to change</Label>
            <Select id="question" name="question" value={questionId} onChange={(e) => {
              const next = answers.find((a) => a.questionId === e.target.value)!;
              setQuestion(next.questionId); setValue(next.value); setPreview(null); setNote(null);
            }}>
              {plan.sections.map((s) => (
                <optgroup key={s.id} label={s.name}>{s.answers.map((a) => <option key={a.id} value={a.questionId}>{a.label}</option>)}</optgroup>
              ))}
            </Select>
          </div>
          <div className="field">
            <Label htmlFor="value">New answer</Label>
            <ValueInput id="value" answer={answer} value={value} onChange={(v) => { setValue(v); setPreview(null); }} describedBy="now" />
          </div>
          <Button type="submit">Show what this touches</Button>
        </form>
        <p id="now" className="small">In the plan now: {answer.display}.</p>
      </section>

      {said('form')}

      {preview && !live && <Alert type="info" slim>The plan moved after this preview. Press Show what this touches again.</Alert>}

      {live && (
        <section className={`preview ${breaks ? 'bad' : 'good'}`} aria-labelledby="headline">
          <h2 id="headline" ref={headline} tabIndex={-1}>{impactHeadline(live.impact)}</h2>
          {live.impact.closest && (
            <p>
              Closest date that breaks no check: <strong>{live.impact.closest.display}</strong>. One day nearer to your date, this fails: {live.impact.closest.limits.map((c) => c.detail).join(' ')}
            </p>
          )}
          {breaks && !live.impact.closest && answer.kind === 'DATE' && <p>No date between today's answer and yours keeps every check passing.</p>}
          {!live.impact.unchanged && (
            <div className="line">
              {live.impact.closest && (
                <Button type="button" onClick={() => { const v = live.impact.closest!.value; setValue(v); void look(v); }}>Use {live.impact.closest.display} instead</Button>
              )}
              <Button type="button" outline={!!live.impact.closest} onClick={() => save(live)}>{breaks ? 'Save this change anyway' : 'Save this change'}</Button>
              {rolePicker}
            </div>
          )}
        </section>
      )}

      <h2 id="signoffs">Sign-offs</h2>
      <div className={`standing ${plan.ready ? 'good' : 'bad'}`}>
        <div><strong>{plan.name}</strong><br />{standing(plan)}{first && <><br />{first}</>}</div>
        <Button type="button" outline={!plan.ready} onClick={send}>Send to clearance</Button>
      </div>
      {said('signoffs')}
      <p className="small">In this demo you may sign for each lead. A signature is stored under that lead’s role.</p>
      <Table bordered fullWidth stackedStyle="default" className="board" aria-labelledby="signoffs">
        <thead>
          <tr>
            <th scope="col">Section</th>
            <th scope="col">Now</th>
            {live && <th scope="col">If you save this</th>}
            <th scope="col">What to do</th>
          </tr>
        </thead>
        <tbody>
          {plan.sections.map((s) => {
            const next = live?.impact.sections.find((x) => x.sectionId === s.sectionId);
            return (
              <tr key={s.id}>
                <th scope="row" data-label="Section"><a href={link(plan.id, 'section', s.sectionId)}>{s.name}</a><div className="small">{s.lead}</div></th>
                <td data-label="Now">
                  <StatusTag status={s.status} />
                  {s.signedAt && <div className="small">Signed {at(s.signedAt)}</div>}
                  <Why section={s} />
                </td>
                {live && next && <td data-label="If you save this" className={next.broken.length ? 'hit' : ''}><After next={next} /></td>}
                <td data-label="What to do" className={s.status === 'HOLDS' ? 'quiet' : ''}>
                  {s.status === 'HOLDS' && <span className="small">Nothing</span>}
                  {s.status === 'FIX' && <a href={link(plan.id, 'section', s.sectionId)}>Fix in {s.name}</a>}
                  {s.status === 'OPEN' && !s.canSign && <a href={link(plan.id, 'section', s.sectionId)}>Fill in {s.name}</a>}
                  {s.canSign && s.status !== 'HOLDS' && (
                    <Button type="button" outline onClick={() => sign(s)}>{s.status === 'OPEN' ? 'Sign off' : 'Confirm'} {s.name}</Button>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </Table>
    </>
  );
}

function Why({ section: s }: { section: Section }) {
  if (s.status === 'HOLDS') return null;
  return (
    <ul className="why">
      {s.moved.map((m) => <li key={m.label}>{m.label} was {m.was} when this was signed. It is now {m.now}, set by the {m.changedBy}.</li>)}
      {s.status === 'CONFIRM' && <li>All checks here still pass.</li>}
      {s.blockers.slice(0, 3).map((b) => <li key={b}>{b}</li>)}
      {s.blockers.length > 3 && <li>And {s.blockers.length - 3} more.</li>}
    </ul>
  );
}

function After({ next }: { next: Impact['sections'][number] }) {
  if (!next.reads) return <><StatusTag status={next.after} /><p className="small">Not touched. Nothing this sign-off rests on reads that answer.</p></>;
  return (
    <>
      <StatusTag status={next.after} />
      <ul className="why">
        {next.broken.map((c) => <li key={c.checkId}><strong>Fails: {c.title}.</strong> {c.detail}</li>)}
        {next.passes.map((c) => <li key={c.checkId}>Passes: {c.title}. {c.detail}</li>)}
      </ul>
    </>
  );
}
