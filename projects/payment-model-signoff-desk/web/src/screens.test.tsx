import { ApolloProvider } from '@apollo/client/react';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import axe from 'axe-core';
import { afterEach, expect, it } from 'vitest';
import { Board } from './Board';
import { AnswerForm } from './SectionPage';
import { makeClient } from './client';
import { OnePlanDocument } from './generated';
import { startedOver } from './text';
import type { Answer, Plan } from './text';

afterEach(cleanup);

const start = {
  __typename: 'Answer', id: '1:perf_start', questionId: 'perf_start', sectionId: 'timeline', label: 'Performance period starts', hint: '', kind: 'DATE',
  value: '2028-01-01', display: 'January 1, 2028', needed: true, revision: 8, changedBy: 'Timeline lead', changedAt: null, readBy: ['Payment'], options: [],
} as Answer;
const check = (outcome: 'PASS' | 'FAIL') => ({ __typename: 'Check' as const, checkId: 'end_after_start', title: 'The period ends after it starts', rule: 'It does.', outcome, detail: outcome, reads: ['Performance period starts'] });
const plan = {
  __typename: 'Plan', id: '1', name: 'Sample', about: '', revision: 30, ready: true, events: [], packages: [],
  sections: [{
    __typename: 'Section', id: '1:timeline', sectionId: 'timeline', name: 'Timeline', lead: 'Timeline lead', status: 'HOLDS', canSign: true,
    signedBy: 'Timeline lead', signedAt: null, blockers: [], moved: [], checks: [check('PASS')], answers: [start],
  }],
} as Plan;

/** A server that answers by operation name and remembers what it was sent. */
function server(replies: Record<string, unknown[]>) {
  const sent: { op: string; variables: Record<string, unknown> }[] = [];
  const client = makeClient((async (_: unknown, init: RequestInit) => {
    const b = JSON.parse(String(init.body));
    sent.push({ op: b.operationName, variables: b.variables });
    const reply = replies[b.operationName]?.shift();
    if (!reply) throw new TypeError('network down');
    return new Response(JSON.stringify({ data: reply }), { headers: { 'Content-Type': 'application/json' } });
  }) as typeof fetch);
  return { client, sent };
}

const conflict = {
  saveAnswer: { __typename: 'AnswerConflict', label: start.label, yours: 'October 1, 2027', yourValue: '2027-10-01', theirs: 'January 8, 2028', theirValue: '2028-01-08', theirRevision: 31, changedBy: 'Model lead', changedAt: null },
};

async function type(user: ReturnType<typeof userEvent.setup>, value: string) {
  const box = screen.getByLabelText('Performance period starts');
  await user.clear(box);
  await user.type(box, value);
}

it('saves against the revision that was read, even when a newer one has arrived meanwhile', async () => {
  const user = userEvent.setup();
  const { client, sent } = server({ SaveAnswer: [conflict, { saveAnswer: { __typename: 'PlanUpdated', plan } }] });
  const ui = (answer: Answer) => <ApolloProvider client={client}><AnswerForm plan={plan} answer={answer} role="Timeline lead" /></ApolloProvider>;
  const { rerender } = render(ui(start));
  await type(user, '2027-10-01');
  rerender(ui({ ...start, value: '2028-01-08', revision: 31 }));
  await user.click(screen.getByRole('button', { name: 'Save' }));
  expect(sent[0]!.variables.expectedRevision).toBe(8);

  const box = await screen.findByRole('alert');
  expect(box.textContent).toContain('The Model lead saved January 8, 2028 while you were typing.');
  expect(document.activeElement).toBe(box);
  await user.click(screen.getByRole('button', { name: 'Save October 1, 2027 instead' }));
  await screen.findByText('Saved.');
  expect(sent[1]!.variables).toMatchObject({ value: '2027-10-01', expectedRevision: 31 });
});

it('keeps what was typed when the server is gone', async () => {
  const user = userEvent.setup();
  const { client } = server({});
  render(<ApolloProvider client={client}><AnswerForm plan={plan} answer={start} role="Timeline lead" /></ApolloProvider>);
  await type(user, '2027-10-01');
  await user.click(screen.getByRole('button', { name: 'Save' }));
  await screen.findByText(/The server did not answer/);
  expect((screen.getByLabelText('Performance period starts') as HTMLInputElement).value).toBe('2027-10-01');
});

it('does not save a half-typed date as a blank answer', async () => {
  const user = userEvent.setup();
  const { client, sent } = server({});
  render(<ApolloProvider client={client}><AnswerForm plan={plan} answer={start} role="Timeline lead" /></ApolloProvider>);
  const field = screen.getByLabelText('Performance period starts') as HTMLInputElement;
  // What a browser reports while the day, month or year is still empty.
  Object.defineProperty(field, 'validity', { value: { badInput: true } });
  fireEvent.change(field, { target: { value: '' } });
  await user.click(screen.getByRole('button', { name: 'Save' }));
  await screen.findByText(/The date is not finished/);
  expect(sent).toHaveLength(0);
});

it('notices when a restart gave the same plan number to a fresh sample', () => {
  expect(startedOver({ id: '1', revision: 40 }, { id: '1', revision: 28 })).toBe(true);
  expect(startedOver({ id: '1', revision: 28 }, { id: '1', revision: 29 })).toBe(false);
  expect(startedOver({ id: '1', revision: 40 }, { id: '2', revision: 28 })).toBe(false);
  expect(startedOver(null, { id: '1', revision: 28 })).toBe(false);
});

it('shows a preview without letting it leak into the plan, and passes the axe rules', async () => {
  const user = userEvent.setup();
  const { client } = server({
    ChangeImpact: [{
      changeImpact: {
        __typename: 'ChangeImpact', label: start.label, was: 'January 1, 2028', now: 'October 1, 2027', value: '2027-10-01', unchanged: false, closest: null,
        sections: [{ __typename: 'SectionImpact', sectionId: 'timeline', name: 'Timeline', lead: 'Timeline lead', before: 'HOLDS', after: 'FIX', reads: true, broken: [check('FAIL')], passes: [] }],
      },
    }],
  });
  client.writeQuery({ query: OnePlanDocument, variables: { id: '1' }, data: { plan } });
  const { container } = render(<ApolloProvider client={client}><Board plan={plan} refresh={async () => {}} /></ApolloProvider>);
  await user.click(screen.getByRole('button', { name: 'Show what this touches' }));
  const head = await screen.findByText(/breaks 1 check and withdraws 1 sign-off/);
  expect(document.activeElement).toBe(head);
  expect(client.readQuery({ query: OnePlanDocument, variables: { id: '1' } })!.plan!.sections[0]!.checks[0]!.outcome).toBe('PASS');
  const result = await axe.run(container, { rules: { 'color-contrast': { enabled: false } } }); // needs a real layout
  expect(result.violations).toEqual([]);
});
