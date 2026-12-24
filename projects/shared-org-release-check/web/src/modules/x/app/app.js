import { LightningElement } from 'lwc';
import { analyze, runSave } from '../../../engine/analyze';
import { applyFix, candidateFixes } from '../../../engine/fixes';
import { decisionRecord } from '../../../engine/record';
import { sampleRelease } from '../../../engine/sample';
import { STANDARDS, teamOf } from '../../../engine/standards';

const WORD = { pass: 'Passes', fail: 'Fails', unknown: 'Cannot prove', none: 'No test' };

export default class App extends LightningElement {
  release;
  included;
  chosen;
  view;
  detail = null;
  findings = [];
  queue = [];
  record = '';
  applied = '';
  problem = '';

  connectedCallback() {
    this.reset();
  }

  reset() {
    this.release = sampleRelease();
    this.included = this.release.changeSets.map((c) => c.id);
    this.chosen = undefined;
    this.applied = '';
    this.refresh();
    this.template.querySelector('x-workbench')?.clear();
  }

  refresh() {
    this.record = '';
    this.problem = '';
    try {
      this.view = analyze(this.release, this.included);
    } catch (e) {
      this.problem = e.message;
      return;
    }
    if (!this.view.results.some((r) => r.saveId === this.chosen)) {
      this.chosen = (this.view.results.find((r) => r.verdict !== 'pass') ?? this.view.results[0])?.saveId;
    }
    // Worked out once per change, not on every render: fixes are tried by running them.
    this.queue = this.buildQueue();
    this.findings = this.buildFindings();
    this.detail = this.buildDetail();
  }

  team(id) {
    return teamOf(this.release, id);
  }

  teams(ids) {
    return ids.map((id) => this.team(id)).join(' + ');
  }

  get banner() {
    const { decision, results, findings, selected } = this.view;
    const failed = results.filter((r) => r.verdict === 'fail').length;
    const unsure = results.filter((r) => r.verdict === 'unknown').length;
    const blocks = findings.filter((f) => f.severity === 'block').length;
    const count = `${selected.length} change set${selected.length === 1 ? '' : 's'}`;
    const ownPass = this.queue.every((set) => !set.included || set.verdict !== 'fail');
    const parts = [];
    if (failed) parts.push(`${failed} save${failed === 1 ? ' fails' : 's fail'}`);
    if (unsure) parts.push(`${unsure} cannot be proved`);
    if (blocks) parts.push(`${blocks} blocking standards finding${blocks === 1 ? '' : 's'}`);
    const title = { go: `Safe to deploy: ${count}`, stop: `Do not deploy these ${count}`, review: `Needs a person: ${count}` }[decision];
    const lead = ownPass && failed ? 'Each passes its own team\'s test. Deployed together: ' : 'In this release: ';
    if (!selected.length) {
      return { title: 'No change sets selected', text: 'Tick at least one in the release queue.', style: 'banner none' };
    }
    return {
      title,
      text: parts.length ? `${lead}${parts.join(', ')}.` : 'Every listed save behaves as expected and no standard blocks.',
      style: `banner ${decision === 'go' ? 'pass' : decision === 'stop' ? 'fail' : 'unknown'}`,
    };
  }

  get recommendation() {
    const { recommended, selected } = this.view;
    if (recommended.length === selected.length) return null;
    return {
      text: recommended.length ? `Largest safe release today: ${this.teams(recommended)}.` : 'No part of this release is safe to deploy.',
      leftOut: this.view.leftOut.map((l) => ({ id: l.id, team: this.team(l.id), reason: l.reason })),
      usable: recommended.length > 0,
    };
  }

  alone(id) {
    const own = this.release.saves.filter((s) => s.owner === id);
    if (!own.length) return 'none';
    const verdicts = own.map((s) => runSave(this.release, s, [id]).verdict);
    return verdicts.includes('fail') ? 'fail' : verdicts.includes('unknown') ? 'unknown' : 'pass';
  }

  buildQueue() {
    return this.release.changeSets.map((c) => {
      const alone = this.alone(c.id);
      return {
        ...c,
        included: this.included.includes(c.id),
        verdict: alone,
        alone: WORD[alone],
        aloneStyle: `tag ${alone}`,
        includeLabel: `Include ${c.team}`,
        mustLabel: `${c.team} must ship`,
      };
    });
  }

  get saves() {
    return this.view.results.map((r) => {
      const save = this.release.saves.find((s) => s.id === r.saveId);
      const production = save.owner === 'production';
      const today = production ? runSave(this.release, save, []).verdict : 'none';
      return {
        id: r.saveId,
        name: save.name,
        owner: production ? 'Must keep working' : `${this.team(save.owner)} test`,
        today: production ? WORD[today] : 'New',
        todayStyle: `tag ${today}`,
        now: WORD[r.verdict],
        nowStyle: `tag ${r.verdict}`,
        cause: r.verdict === 'pass' ? '' : r.cause.length ? this.teams(r.cause) : 'Production itself',
        rowStyle: r.saveId === this.chosen ? 'chosen' : '',
      };
    });
  }

  buildDetail() {
    const result = this.view.results.find((r) => r.saveId === this.chosen);
    if (!result) return null;
    const save = this.release.saves.find((s) => s.id === result.saveId);
    return {
      result,
      save,
      cause: result.cause.map((id) => this.team(id)),
      fixes: result.verdict === 'pass' ? [] : candidateFixes(this.release, this.included, result.saveId),
      teams: Object.fromEntries(['production', ...this.release.changeSets.map((c) => c.id)].map((id) => [id, this.team(id)])),
      names: Object.fromEntries(this.release.saves.map((s) => [s.id, s.name])),
    };
  }

  buildFindings() {
    return this.view.findings.map((f) => ({
      ...f,
      team: this.team(f.set),
      style: `tag ${f.severity}`,
      label: f.severity === 'block' ? 'Blocks' : 'Warning',
      fix: f.standard === 'org-wide-access' ? candidateFixes(this.release, this.included, f.id)[0] : undefined,
    }));
  }

  get noFindings() {
    return !this.view.findings.length;
  }

  get standards() {
    return STANDARDS.map((s) => {
      const value = this.release.standards[s.id];
      return {
        ...s,
        options: [['block', 'Blocks'], ['warn', 'Warns'], ['off', 'Off']].map(([id, label]) => ({ id, label, selected: id === value })),
      };
    });
  }

  choose(event) {
    this.chosen = event.currentTarget.dataset.id;
    this.detail = this.buildDetail();
  }

  include(event) {
    const id = event.target.dataset.id;
    this.included = event.target.checked ? [...this.included, id] : this.included.filter((x) => x !== id);
    this.refresh();
  }

  mustShip(event) {
    const set = this.release.changeSets.find((c) => c.id === event.target.dataset.id);
    set.mustShip = event.target.checked;
    this.release = { ...this.release };
    this.refresh();
  }

  useRecommended() {
    this.included = [...this.view.recommended];
    this.refresh();
  }

  severity(event) {
    this.release = { ...this.release, standards: { ...this.release.standards, [event.target.dataset.id]: event.target.value } };
    this.refresh();
  }

  apply(fix) {
    this.release = applyFix(this.release, fix);
    this.applied = `Applied: ${fix.title}. ${fix.consequence}`;
    this.refresh();
    this.template.querySelector('x-workbench').clear();
  }

  applyFromTrace(event) {
    this.apply(event.detail);
  }

  applyFromFinding(event) {
    const finding = this.findings.find((f) => f.id === event.target.dataset.id);
    this.apply(finding.fix);
  }

  changed(event) {
    this.release = event.detail.release;
    if (event.detail.added) this.included = [...this.included, event.detail.added];
    this.applied = event.detail.message;
    this.refresh();
  }

  write() {
    this.record = decisionRecord(this.release, this.view);
  }

  download() {
    const link = this.template.querySelector('a.download');
    link.href = URL.createObjectURL(new Blob([this.record], { type: 'text/markdown' }));
    link.click();
    URL.revokeObjectURL(link.href);
  }
}
