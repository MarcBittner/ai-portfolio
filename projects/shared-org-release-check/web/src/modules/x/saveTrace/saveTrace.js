import { LightningElement, api } from 'lwc';

const show = (v) => (v === null || v === undefined || v === '' ? '(empty)' : String(v));

export default class SaveTrace extends LightningElement {
  @api detail;

  get name() {
    return this.detail.save.name;
  }

  get input() {
    const { save } = this.detail;
    const fields = Object.entries(save.values).map(([k, v]) => `${k} = ${show(v)}`).join(', ');
    const old = save.before ? ` Stored record: ${Object.entries(save.before).map(([k, v]) => `${k} = ${show(v)}`).join(', ')}.` : '';
    return `${save.before ? 'Update' : 'Insert'} by the ${save.user.profile} profile: ${fields}.${old}`;
  }

  get summary() {
    const { result, save } = this.detail;
    if (result.verdict === 'pass') {
      return { style: 'result pass', text: result.status === 'blocked' ? 'Refused, as it should be.' : 'Saved, with the expected values.' };
    }
    const parts = [
      ...result.errors.map((e) => `Refused: ${e}`),
      ...result.mismatches.map((m) => `Saved without any error, but ${m.field} is ${show(m.actual)}, not ${show(m.expected)}.`),
      ...result.reasons.map((r) => (r.endsWith('.') ? r : `${r}.`)),
    ];
    if (!parts.length && save.expect.result === 'blocked') parts.push('Saved, but it should have been refused.');
    return { style: `result ${result.verdict}`, text: parts.join(' ') };
  }

  get together() {
    const { cause, result } = this.detail;
    if (result.verdict === 'pass' || !cause.length) return '';
    return cause.length === 1
      ? `${cause[0]} alone is enough to cause this.`
      : `This happens only when ${cause.join(' and ')} are both deployed.`;
  }

  get steps() {
    const { result, teams } = this.detail;
    return result.trace.map((s, i) => {
      const refused = s.effects.some((e) => e.kind === 'error');
      const skipped = s.effects.some((e) => e.kind === 'note');
      return {
        key: `${i}`,
        number: i + 1,
        phase: s.phase,
        component: s.component,
        team: teams[s.set],
        style: refused ? 'refused' : skipped ? 'skipped' : s.effects.length ? 'changed' : 'quiet',
        effects: s.effects.length
          ? s.effects.map((e, n) => ({
              key: `${i}-${n}`,
              text: e.kind === 'set' ? `${e.field}: ${show(e.from)} → ${show(e.to)}` : e.kind === 'error' ? `Refuses the save: ${e.text}` : e.text,
            }))
          : [{ key: `${i}-0`, text: s.phase.startsWith('Validation') ? 'Does not fire' : 'No change' }],
      };
    });
  }

  get overwrites() {
    return this.detail.result.overwrites.map((o, i) => ({
      key: `${i}`,
      text: `${o.second} overwrites ${o.field} set by ${o.first}: ${show(o.from)} → ${show(o.to)}.`,
    }));
  }

  get final() {
    const { record, status } = this.detail.result;
    if (status === 'blocked') return 'Nothing is saved.';
    return `Record as committed: ${Object.entries(record).map(([k, v]) => `${k} = ${show(v)}`).join(', ')}.`;
  }

  get fixes() {
    const { fixes, names } = this.detail;
    return fixes.map((f, i) => ({
      key: `${i}`,
      index: i,
      title: f.title,
      consequence: f.consequence,
      repairs: f.repairs.map((id) => names[id] ?? id).join('; '),
      remaining: f.stillFails.map((id) => names[id] ?? 'a blocking standards finding').join('; '),
      code: f.preview,
    }));
  }

  get needsFix() {
    return this.detail.result.verdict !== 'pass';
  }

  get noFix() {
    return this.needsFix && !this.detail.fixes.length;
  }

  apply(event) {
    this.dispatchEvent(new CustomEvent('applyfix', { detail: this.detail.fixes[Number(event.target.dataset.index)] }));
  }
}
