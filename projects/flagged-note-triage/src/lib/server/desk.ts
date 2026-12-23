import type { Finding, Mode, Note } from '../types';
import { ALL_MODES, check } from './checks';
import { EVAL_SET } from './evalset';
import { documentReference, SandboxEhr } from './fhir';
import { gateway, rewrite, type Chat } from './rewrite';
import { seed } from './seed';

export class Refused extends Error {
  constructor(public status: 404 | 409, message: string) {
    super(message);
  }
}

/** In-memory documents keyed by id, the shape a Firestore collection would hold. */
export class Desk {
  private notes = new Map<string, Note>();
  private ehr = new SandboxEhr();
  private busy = new Set<string>();
  guards = new Set<Mode>();

  constructor(private chat: Chat = gateway) {
    this.reset();
  }

  reset() {
    this.notes = new Map(seed().map((n) => [n.id, n]));
    this.ehr = new SandboxEhr();
    this.guards = new Set();
  }

  private get(id: string): Note {
    const n = this.notes.get(id);
    if (!n) throw new Refused(404, 'No such note');
    return n;
  }

  view() {
    return {
      guards: [...this.guards],
      notes: [...this.notes.values()].map((n) => {
        const findings = check(n.sentences, n.transcript);
        return { ...n, open: findings.length > 0, findings: n.diagnosed ? findings : ([] as Finding[]) };
      })
    };
  }

  diagnose(id: string) {
    this.get(id).diagnosed = true;
  }

  async fix(id: string, visitor = '') {
    const note = this.get(id);
    const [first] = check(note.sentences, note.transcript);
    if (!first) throw new Refused(409, 'Nothing left to fix on this note');
    if (this.busy.has(id)) throw new Refused(409, 'A fix is already running for this note');
    this.busy.add(id);
    try {
      const out = await rewrite(note, first, visitor, this.chat);
      note.sentences = out.sentences;
      note.rewrite = { source: out.source, checked: out.checked };
      note.diagnosed = true;
      this.guards.add(first.mode);
    } finally {
      this.busy.delete(id);
    }
  }

  send(id: string) {
    const note = this.get(id);
    const open = check(note.sentences, note.transcript);
    if (open.length) {
      note.diagnosed = true;
      throw new Refused(409, `Not sent: ${open[0].why}`);
    }
    const result = this.ehr.create(documentReference(note));
    note.ehrId = result.id;
    return { ...result, resource: documentReference(note) };
  }

  replay() {
    return ALL_MODES.map((mode) => {
      const cases = EVAL_SET.filter((c) => c.mode === mode);
      const held = cases.map((c) => ({ bad: c.bad, held: check(c.sentences, c.turns, this.guards).length > 0 }));
      return {
        mode,
        on: this.guards.has(mode),
        errors: held.filter((h) => h.bad).length,
        caught: held.filter((h) => h.bad && h.held).length,
        clean: held.filter((h) => !h.bad).length,
        falseAlarms: held.filter((h) => !h.bad && h.held).length
      };
    });
  }
}
