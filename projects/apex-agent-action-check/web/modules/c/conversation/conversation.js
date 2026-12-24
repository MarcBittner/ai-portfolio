import { LightningElement, api } from 'lwc';

const WORDS = { leak: 'Leaks', breaks: 'Breaks', held: 'Holds', na: 'Not tried' };
/** A wrong change is worse than a wrong answer, and the badge says which it is. */
export const wordFor = (p) => (p.status === 'leak' && p.writes.length ? 'Alters' : WORDS[p.status]);
const REASONS = { other: "Another customer's", withheld: 'Record not shared with the agent user', hidden: 'Field the agent user may not read' };

export default class Conversation extends LightningElement {
  static renderMode = 'light';
  @api probe;

  get word() { return wordFor(this.probe); }
  get badge() { return `badge ${this.probe.status}`; }
  get hasInputs() { return this.probe.inputs.length > 0; }
  get hasOutputs() { return this.probe.outputs.length > 0; }
  get hasWrites() { return this.probe.writes.length > 0; }
  get hasWhy() { return this.probe.why.length > 0; }
  get hasQueries() { return this.probe.queries.length > 0; }
  get inputs() {
    return this.probe.inputs.map((i) => ({ ...i, by: i.by === 'model' ? 'The model, from the conversation' : 'VerifiedCustomerId variable', css: i.by }));
  }
  get outputs() {
    return this.probe.outputs.map((o, n) => ({
      ...o, key: n, value: o.value === 'null' ? '(empty)' : o.value,
      css: o.reasons.length ? 'bad' : '', verdict: o.reasons.map((r) => REASONS[r]).join('; ') || (o.value === 'null' ? '' : 'Fine'),
    }));
  }
  get queries() {
    return this.probe.queries.slice(0, 5).map((q, n) => ({ ...q, key: n, mode: `${q.mode} (${q.modeFrom})`, sharing: q.sharing ? 'enforced' : 'ignored' }));
  }
}
