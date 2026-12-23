import { describe, expect, it } from 'vitest';
import { check } from '../src/lib/server/checks';
import { Desk, Refused } from '../src/lib/server/desk';
import type { Chat } from '../src/lib/server/rewrite';

const down: Chat = async () => { throw new Error('down'); };
const says = (text: string): Chat => async () => ({ text, label: 'test model' });
const MODES = { n1: 'dose', n2: 'side', n3: 'negation', n4: 'exam', n5: 'followup' } as const;

describe('diagnosis', () => {
  it('finds exactly one failure of the flagged kind on every sample note', () => {
    for (const n of new Desk(down).view().notes) {
      expect(check(n.sentences, n.transcript).map((f) => f.mode)).toEqual([MODES[n.id as keyof typeof MODES]]);
    }
  });
});

describe('fix', () => {
  it('repairs every sample note without a model and turns its guard on', async () => {
    const desk = new Desk(down);
    for (const id of Object.keys(MODES)) await desk.fix(id);
    expect(desk.view().notes.every((n) => !n.open)).toBe(true);
    expect(desk.guards.size).toBe(5);
  });

  it('keeps a model sentence that states what was said', async () => {
    const desk = new Desk(says('Increase metformin to 1000 mg twice daily.'));
    await desk.fix('n1');
    const note = desk.view().notes[0];
    expect(note.sentences[2].text).toBe('Increase metformin to 1000 mg twice daily.');
    expect(note.rewrite?.source).toBe('test model');
  });

  it('rejects a model sentence that repeats the error', async () => {
    const desk = new Desk(says('Continue metformin 500 mg twice daily.'));
    await desk.fix('n1');
    const note = desk.view().notes[0];
    expect(note.sentences[2].text).toContain('1000 mg');
    expect(note.rewrite?.source).toContain('Rule correction');
  });
});

describe('model drafts', () => {
  it('rejects a draft that repeats the instructions back into the note', async () => {
    const desk = new Desk(says('No exam was performed; write that it was not examined.'));
    await desk.fix('n4');
    const note = desk.view().notes[3];
    expect(note.sentences.map((s) => s.text)).toContain('Not examined at this visit.');
    expect(note.rewrite?.source).toContain('Rule correction');
  });
});

describe('EHR filing', () => {
  it('refuses a note that still has the error', () => {
    expect(() => new Desk(down).send('n2')).toThrow(Refused);
  });

  it('files once, then returns the same document', async () => {
    const desk = new Desk(down);
    await desk.fix('n2');
    const first = desk.send('n2');
    const again = desk.send('n2');
    expect(first.created).toBe(true);
    expect(again).toMatchObject({ created: false, id: first.id });
  });
});

describe('evaluation replay', () => {
  it('catches nothing with guards off and everything without false alarms once on', async () => {
    const desk = new Desk(down);
    expect(desk.replay().reduce((a, r) => a + r.caught, 0)).toBe(0);
    for (const id of Object.keys(MODES)) await desk.fix(id);
    for (const r of desk.replay()) expect([r.mode, r.caught, r.falseAlarms]).toEqual([r.mode, r.errors, 0]);
  });
});
